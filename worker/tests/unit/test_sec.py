"""SEC parsers on saved filings: filing lists, 8-K and 6-K text, Form 4 (SPEC 8.2, 14).

The fixtures are real filings saved by scripts/fetch_fixtures.py --sec. Expected values were
read off the files by hand.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from tidings.sec.filing_text import (
    combine,
    eight_k_paragraphs,
    exhibit_paragraphs,
    first_exhibit,
    from_excerpt,
    html_to_paragraphs,
    items_in_text,
    parse_index,
    six_k_paragraphs,
    to_excerpt,
)
from tidings.sec.form4 import parse_form4
from tidings.sec.submissions import parse_submissions

SEC = Path(__file__).resolve().parents[1] / "fixtures" / "sec"


def read(rel: str) -> str:
    return (SEC / rel).read_text(encoding="utf-8")


# --- filing lists --------------------------------------------------------------------------


def test_submissions_keep_only_watched_forms() -> None:
    refs = parse_submissions(json.loads(read("submissions_AAPL.json")))
    # Of the 40 newest Apple filings saved, 25 are Form 4, 2 are 8-K and 1 is the 10-K
    # (read for its risk factors); the rest (144s, proxy...) are not read.
    assert len(refs) == 28
    assert {r.form for r in refs} == {"4", "8-K", "10-K"}
    newest = refs[0]
    assert newest.accession == "0001140361-26-046868"
    assert newest.cik == "0000320193"
    assert newest.filed_at == datetime(2026, 12, 3, 23, 35, 15, tzinfo=UTC)
    assert newest.form4_xml_name == "form4.xml"  # not xslF345X06/form4.xml
    assert newest.index_url.endswith("/320193/000114036126046868/0001140361-26-046868-index.html")


def test_submissions_8k_items() -> None:
    refs = parse_submissions(json.loads(read("submissions_AAPL.json")))
    eight_ks = [r for r in refs if r.form == "8-K"]
    assert eight_ks[0].items == ("8.01", "9.01")
    assert eight_ks[1].items == ("2.02", "9.01")


def test_adr_files_6k() -> None:
    refs = parse_submissions(json.loads(read("submissions_INFY.json")))
    six_ks = [r for r in refs if r.form == "6-K"]
    assert len(six_ks) == 19
    assert six_ks[0].description == "DISCLOSURE OF RESULTS OF OPERATIONS AND FINANCIAL CONDITION"


# --- 8-K text: three companies ---------------------------------------------------------------


def test_8k_msft_officer_change() -> None:
    paras = eight_k_paragraphs(read("8k/0001193125-26-448357/d177209d8k.htm"))
    assert items_in_text(paras) == ["5.02"]
    assert paras[0].startswith("Item 5.02. Departure of Directors")
    assert "Emma N. Walmsley" in paras[1]
    joined = " ".join(paras)
    # The hidden XBRL block, the cover page and the signature block are gone.
    assert "msft:Notes" not in joined
    assert "Indicate by check mark" not in joined
    assert "Corporate Secretary" not in joined


def test_8k_nvda_names_its_ceo() -> None:
    paras = eight_k_paragraphs(read("8k/0001045810-26-000090/nvda-20261122.htm"))
    assert len(paras) == 4
    assert (
        "reinstated Jen-Hsun Huang as NVIDIA\u2019s President, Chief Executive Officer" in paras[1]
    )


def test_8k_jpm_skips_9_01() -> None:
    paras = eight_k_paragraphs(read("8k/0000019617-26-000424/jpm-20261207.htm"))
    assert items_in_text(paras) == ["5.02"]
    assert "elected Paul Ryan as a director" in paras[1]


def test_8k_contents_entries_are_dropped() -> None:
    # Amazon's 8-K opens with a contents line, "ITEM 8.01. OTHER EVENTS. 3".
    paras = eight_k_paragraphs(read("8k/0001104659-26-134848/tm2631152d1_8k.htm"))
    assert paras[0] == "ITEM 8.01. OTHER EVENTS."
    assert "$13,000,000,000 aggregate principal amount" in paras[1]
    assert "Table of Contents" not in paras


def test_short_8k_adds_its_press_release() -> None:
    idx = parse_index(read("8k/0000320193-26-000024-index.html"))
    ex = first_exhibit(idx)
    assert ex is not None and ex.document == "a8-kex991q4202609262026.htm"
    main = eight_k_paragraphs(read("8k/0000320193-26-000024/aapl-20261102.htm"))
    exhibit = exhibit_paragraphs(read(f"8k/0000320193-26-000024/{ex.document}"))
    paras = combine(main, exhibit)
    assert "Apple reports fourth quarter results" in paras
    # SEC's attachment header (<TYPE>EX-99.1, <SEQUENCE>2, <FILENAME>...) is not text.
    assert "EX-99.1" not in paras
    assert sum(len(p) for p in paras) <= 20_000


# --- 6-K -----------------------------------------------------------------------------------


def test_6k_infosys_cover_removed_and_lines_joined() -> None:
    paras = six_k_paragraphs(read("6k/0001067491-26-000042/index.htm"))
    joined = " ".join(paras)
    assert "Indicate by check mark" not in joined
    # The filing breaks this sentence over two lines in its HTML; it stays one paragraph.
    assert any(p.startswith('The following information shall not be deemed "filed"') for p in paras)
    # A real sentence that mentions the SEC is kept (only whole cover lines are dropped).
    assert any("furnishes the United States Securities and Exchange Commission" in p for p in paras)


def test_6k_exhibit_with_odd_type_label() -> None:
    # Infosys labels its outcome-of-board-meeting attachment "EX-99.1 CHARTER".
    idx = parse_index(read("6k/0001067491-26-000042-index.html"))
    ex = first_exhibit(idx)
    assert ex is not None
    assert (ex.document, ex.type) == ("exv99w01.htm", "EX-99.1 CHARTER")


def test_6k_signature_block_cut() -> None:
    paras = six_k_paragraphs(read("6k/0001193125-25-316182/d561946d6k.htm"))
    assert paras[0] == "EXPLANATORY NOTE"
    assert not any(p.startswith("Pursuant to the requirements") for p in paras)


def test_excerpt_round_trip() -> None:
    paras = ["One.", "Two."]
    assert from_excerpt(to_excerpt(paras)) == paras


def test_hidden_and_noise_lines() -> None:
    html = (
        '<div style="display:none">hidden</div><p>Item 8.01 Other Events.</p><p>2</p>'
        "<p>The\nfollowing text</p><p>Page 3 of 9</p>"
    )
    assert html_to_paragraphs(html) == ["Item 8.01 Other Events.", "The following text"]


# --- Form 4 --------------------------------------------------------------------------------


def form4(name: str) -> bytes:
    return (SEC / "form4" / name).read_bytes()


def test_form4_purchase() -> None:
    f = parse_form4(form4("INTC_0000050863-26-000195.xml"))
    assert (f.symbol, f.issuer_cik) == ("INTC", "0000050863")
    assert f.is_officer and f.is_director and f.officer_title == "CEO"
    assert not f.plan_10b5_1
    [t] = f.trades
    assert (t.code, t.shares, t.price) == ("P", Decimal("150000"), Decimal("64.7312"))


def test_form4_sale_under_plan() -> None:
    f = parse_form4(form4("AAPL_0001140361-26-046868.xml"))
    assert f.plan_10b5_1
    [t] = f.trades
    assert (t.code, t.shares, t.price) == ("S", Decimal("2398"), Decimal("350.93"))


def test_form4_exercise_then_sale() -> None:
    f = parse_form4(form4("KO_0000021344-26-000179.xml"))
    assert [t.code for t in f.trades] == ["M", "S", "M", "S"]
    assert f.derivative_rows == 2


def test_form4_derivative_only() -> None:
    f = parse_form4(form4("PFE_0001225208-26-009250.xml"))
    assert f.trades == ()
    assert f.derivative_rows == 1
