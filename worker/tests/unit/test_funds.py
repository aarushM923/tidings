"""Fund readers for the check-up (SPEC 19.3, 19.6): N-PORT holdings, prospectus fees, OpenFIGI.

Fixtures are real filings, fetched once in December 2026 and cut down to stay small:

- tests/fixtures/sec/nport/: N-PORT-P primary_doc.xml for SPY (period 2026-09-30, 504 rows),
  QQQ (2026-09-30, 104 rows) and ARKK (actively managed, 2026-07-31, 47 rows). Each keeps
  its header untouched, the first 8 common-stock rows ("EC") and every non-stock row; the
  other common-stock rows were cut. So `other_pct` below is 1 minus the 8 kept rows, not
  the fund's real cash share.
- tests/fixtures/sec/nport/company_tickers_mf.json: SEC's fund ticker list, cut to 5 share
  classes plus one row without a symbol (the real file had 28,685 rows).
- tests/fixtures/sec/485bpos/: the fee tables of ARKK's 485BPOS (0001213900-26-123611) and
  QQQ's (0001104659-25-123273) with only the XBRL contexts they use. ARKK's file also keeps
  the ARK DIET Q1 Buffer ETF table, the one fund in that filing with a fee waiver. SPY's file
  is the fee table of its 485BPOS (0001193125-26-022316), which has no XBRL at all. The
  three filing index pages and one series feed are saved whole.
- tests/fixtures/openfigi/mapping_response.json: one real answer from OpenFIGI's mapping API
  for 5 jobs (Apple by CUSIP and by ISIN, Kratos, Amazon, and a made-up CUSIP).

Every expected number was read off those files by hand.
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import pytest

from tidings.funds.fees import Fee, latest_fee, parse_expense_ratio
from tidings.funds.figi import OpenFigi, make_client, pick_ticker
from tidings.funds.nport import (
    MAX_NPORT_OPENED,
    FundId,
    Holdings,
    fund_ids,
    latest_holdings,
    parse_nport,
    single_fund_id,
)
from tidings.sec.edgar import Edgar, parse_series_feed
from tidings.sec.filing_text import FilingDoc, parse_index
from tidings.sec.submissions import FilingRef

FIX = Path(__file__).resolve().parents[1] / "fixtures"
NPORT = FIX / "sec" / "nport"
PROSPECTUS = FIX / "sec" / "485bpos"
NOW = datetime(2026, 12, 8, 15, 0, tzinfo=UTC)

SPY_NPORT = "0001410368-26-123764"
QQQ_NPORT = "0001067839-26-000035"
ARKK_NPORT = "0000940400-26-037955"
ARKK_485 = "0001213900-26-123611"
QQQ_485 = "0001104659-25-123273"
SPY_485 = "0001193125-26-022316"

ARKK = FundId("ARKK", "0001579982", "S000042977", "C000133121")
QQQ = FundId("QQQ", "0001067839", "S000101292", "C000271435")
SPY = single_fund_id("SPY", 884394)


def nport(symbol: str, accession: str) -> str:
    return (NPORT / f"{symbol}_{accession}.xml").read_text(encoding="utf-8")


def prospectus(symbol: str, accession: str) -> str:
    return (PROSPECTUS / f"{symbol}_{accession}.htm").read_text(encoding="utf-8")


def ref(accession: str, cik: str, form: str, day: int, month: int = 11) -> FilingRef:
    return FilingRef(accession, cik, form, datetime(2026, month, day, 20, tzinfo=UTC), (), "", "")


class FakeSec:
    """Serves saved filings instead of SEC. Records which documents were opened."""

    def __init__(
        self,
        *,
        series: dict[tuple[str, str], list[FilingRef]] | None = None,
        by_cik: dict[str, list[FilingRef]] | None = None,
        docs: dict[tuple[str, str], str] | None = None,
        indexes: dict[str, list[FilingDoc]] | None = None,
    ) -> None:
        self.series = series or {}
        self.by_cik = by_cik or {}
        self.docs = docs or {}
        self.indexes = indexes or {}
        self.opened: list[tuple[str, str]] = []

    def series_filings(self, series_id: str, form: str, now: datetime) -> list[FilingRef]:
        return self.series.get((series_id, form), [])

    def fund_filings(self, cik: str, now: datetime, forms: frozenset[str]) -> list[FilingRef]:
        return [r for r in self.by_cik.get(cik, []) if r.form in forms]

    def filing_index(self, ref: FilingRef, now: datetime) -> list[FilingDoc]:
        return self.indexes[ref.accession]

    def document(self, ref: FilingRef, name: str, now: datetime) -> str:
        self.opened.append((ref.accession, name))
        return self.docs[(ref.accession, name)]


# --- ticker to fund ---------------------------------------------------------------------------


def test_fund_ids_from_sec_list() -> None:
    funds = fund_ids(json.loads((NPORT / "company_tickers_mf.json").read_text()))
    # 6 rows saved; the one without a symbol is skipped.
    assert sorted(funds) == ["ARKK", "IVV", "QQQ", "VFIAX", "VOO"]
    assert funds["ARKK"] == ARKK
    assert funds["QQQ"] == QQQ
    # VOO and VFIAX are two share classes of the same Vanguard fund (one series).
    assert funds["VOO"] == FundId("VOO", "0000036405", "S000002839", "C000092055")
    assert funds["VFIAX"].series_id == funds["VOO"].series_id
    # SPY is a unit investment trust, not in the fund list at all.
    assert "SPY" not in funds


def test_single_fund_id_for_a_unit_trust() -> None:
    assert single_fund_id("spy", 884394) == FundId("SPY", "0000884394", "", "")


# --- N-PORT parsing -----------------------------------------------------------------------


def test_arkk_holdings() -> None:
    h = parse_nport(nport("ARKK", ARKK_NPORT), ARKK_NPORT)
    assert h.as_of == date(2026, 7, 31)
    assert h.accession == ARKK_NPORT
    # 8 common-stock rows kept; the OpenAI preferred shares (EP, 3.10%) and the Goldman
    # Sachs money market fund (STIV, 0.16%) are not stock and go to "Other".
    assert len(h.positions) == 8
    first = h.positions[0]
    assert first.name == "KRATOS DEFENSE & SECURITY SOLUTIONS INC"  # &amp; read as &
    assert first.cusip == "50077B207"
    assert first.isin == "US50077B2079"
    assert first.pct == Decimal("0.01164022095894")  # pctVal 1.164022095894 (%)
    assert all("OPENAI" not in p.name for p in h.positions)
    # Kept pctVal by hand: 1.164022095894 + 0.586909065948 + 1.917645502013
    # + 1.243397108337 + 3.114665709767 + 0.970208485995 + 1.788801375822 + 0.964832884310
    # = 11.750482228086%, so Other = 1 - 0.11750482228086.
    assert h.other_pct == Decimal("0.88249517771914")


def test_spy_holdings_skip_the_derivative_row() -> None:
    h = parse_nport(nport("SPY", SPY_NPORT), SPY_NPORT)
    assert h.as_of == date(2026, 9, 30)
    assert len(h.positions) == 8
    amd = next(p for p in h.positions if p.cusip == "007903107")
    assert amd.name == "Advanced Micro Devices Inc"
    assert amd.pct == Decimal("0.01514095224046")
    # The Hologic rights (assetCat DE, CUSIP 436CVR021) are a derivative, not a stock. Its
    # derivative block names Hologic's own CUSIP deeper down; that must not leak in either.
    assert all(p.cusip not in ("436CVR021", "436440101") for p in h.positions)
    # 0.075628021497 + 0.016155976758 + 0.253336054300 + 0.259306549174 + 0.700726504856
    # + 0.144439901403 + 1.514095224046 + 0.074036927408 = 3.037725159442%
    assert h.other_pct == Decimal("0.96962274840558")


def test_qqq_holdings_keep_foreign_isin() -> None:
    h = parse_nport(nport("QQQ", QQQ_NPORT), QQQ_NPORT)
    assert h.as_of == date(2026, 9, 30)
    assert len(h.positions) == 8
    ccep = h.positions[0]
    assert (ccep.name, ccep.cusip, ccep.isin) == (
        "Coca-Cola Europacific Partners PLC",
        "G25839104",
        "GB00BDCPN049",
    )
    assert ccep.pct == Decimal("0.00185179406694")
    # Two Invesco cash funds (STIV, CUSIP "N/A") and a derivative row are not kept.
    assert all(p.cusip is not None for p in h.positions)
    # 0.185179406694 + 0.143653125958 + 0.228156526226 + 0.512436823503 + 0.237944863373
    # + 2.533638584830 + 0.172790790886 + 0.217936922441 = 4.231737043911%
    assert h.other_pct == Decimal("0.95768262956089")


def test_placeholder_ids_become_none() -> None:
    xml = nport("ARKK", ARKK_NPORT)
    xml = xml.replace("<cusip>50077B207</cusip>", "<cusip>000000000</cusip>")
    xml = xml.replace('<isin value="US50077B2079"/>', '<isin value="N/A"/>')
    first = parse_nport(xml, ARKK_NPORT).positions[0]
    assert (first.cusip, first.isin) == (None, None)


def test_short_stock_is_other() -> None:
    xml = nport("ARKK", ARKK_NPORT).replace(
        "<payoffProfile>Long</payoffProfile>", "<payoffProfile>Short</payoffProfile>", 1
    )
    h = parse_nport(xml, ARKK_NPORT)
    # Kratos (1.164022095894%) is now short, so it moves from the positions to Other.
    assert len(h.positions) == 7
    assert h.other_pct == Decimal("0.88249517771914") + Decimal("0.01164022095894")


# --- finding the newest N-PORT for a fund -------------------------------------------------


def test_latest_holdings_by_series() -> None:
    newest = ref(ARKK_NPORT, ARKK.cik, "NPORT-P", 22, month=9)
    older = ref("0000940400-26-025084", ARKK.cik, "NPORT-P", 23, month=6)
    sec = FakeSec(
        series={(ARKK.series_id, "NPORT-P"): [older, newest]},
        docs={(ARKK_NPORT, "primary_doc.xml"): nport("ARKK", ARKK_NPORT)},
    )
    h = latest_holdings(sec, ARKK, NOW)
    assert isinstance(h, Holdings)
    assert h.accession == ARKK_NPORT  # sorted newest first before opening
    assert sec.opened == [(ARKK_NPORT, "primary_doc.xml")]


def test_latest_holdings_checks_series_when_list_is_whole_trust() -> None:
    # With no series list, the trust's whole filing list is read. The newest filing there is
    # for another series (here QQQ's file stands in for a sister fund), so it is skipped.
    other = ref(QQQ_NPORT, ARKK.cik, "NPORT-P", 25)
    mine = ref(ARKK_NPORT, ARKK.cik, "NPORT-P", 22, month=9)
    sec = FakeSec(
        by_cik={ARKK.cik: [mine, other]},
        docs={
            (QQQ_NPORT, "primary_doc.xml"): nport("QQQ", QQQ_NPORT),
            (ARKK_NPORT, "primary_doc.xml"): nport("ARKK", ARKK_NPORT),
        },
    )
    h = latest_holdings(sec, ARKK, NOW)
    assert h is not None and h.accession == ARKK_NPORT
    assert [a for a, _ in sec.opened] == [QQQ_NPORT, ARKK_NPORT]


def test_latest_holdings_for_a_unit_trust() -> None:
    # SPY's N-PORT names no series, which is what a fund with no series id expects.
    sec = FakeSec(
        by_cik={SPY.cik: [ref(SPY_NPORT, SPY.cik, "NPORT-P", 25)]},
        docs={(SPY_NPORT, "primary_doc.xml"): nport("SPY", SPY_NPORT)},
    )
    h = latest_holdings(sec, SPY, NOW)
    assert h is not None and h.as_of == date(2026, 9, 30)


def test_latest_holdings_gives_up_after_the_cap() -> None:
    refs = [ref(f"0000000000-26-{i:06d}", ARKK.cik, "NPORT-P", 1 + i % 28) for i in range(50)]
    sec = FakeSec(
        by_cik={ARKK.cik: refs},
        docs={(r.accession, "primary_doc.xml"): nport("QQQ", QQQ_NPORT) for r in refs},
    )
    assert latest_holdings(sec, ARKK, NOW) is None
    assert len(sec.opened) == MAX_NPORT_OPENED == 40


def test_latest_holdings_none_when_nothing_filed() -> None:
    assert latest_holdings(FakeSec(), ARKK, NOW) is None


# --- series feed --------------------------------------------------------------------------


def test_series_feed() -> None:
    xml = (PROSPECTUS / "series_S000042977_485BPOS.atom.xml").read_text(encoding="utf-8")
    refs = parse_series_feed(xml, "485BPOS")
    # 4 entries saved, each filing listed twice.
    assert [r.accession for r in refs] == [ARKK_485, "0001213900-25-115285"]
    first = refs[0]
    assert first.cik == "0001579982"
    assert first.form == "485BPOS"
    # <updated>2026-11-24T15:07:27-05:00</updated> is 20:07:27 UTC.
    assert first.filed_at == datetime(2026, 11, 24, 20, 7, 27, tzinfo=UTC)
    assert first.index_url == (
        "https://www.sec.gov/Archives/edgar/data/1579982/000121390026123611/"
        "0001213900-26-123611-index.html"
    )
    assert parse_series_feed(xml, "NPORT-P") == []


def test_edgar_fund_methods_use_the_right_urls(tmp_path: Path) -> None:
    feed = (PROSPECTUS / "series_S000042977_485BPOS.atom.xml").read_bytes()
    mf = (NPORT / "company_tickers_mf.json").read_bytes()
    submissions = json.dumps(
        {
            "cik": "884394",
            "filings": {
                "recent": {
                    "form": ["NPORT-P", "497", "485BPOS"],
                    "accessionNumber": [SPY_NPORT, "x", SPY_485],
                    "acceptanceDateTime": ["2026-11-25T16:00:00.000Z"] * 3,
                    "primaryDocument": ["xslFormNPORT-P_X01/primary_doc.xml", "a", "b"],
                }
            },
        }
    ).encode()
    asked: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        asked.append(str(request.url))
        if "browse-edgar" in str(request.url):
            return httpx.Response(200, content=feed)
        if "company_tickers_mf" in str(request.url):
            return httpx.Response(200, content=mf)
        return httpx.Response(200, content=submissions)

    edgar = Edgar(httpx.Client(transport=httpx.MockTransport(handler)), cache_dir=tmp_path)
    assert len(edgar.series_filings("S000042977", "485BPOS", NOW)) == 2
    assert "CIK=S000042977&type=485BPOS" in asked[0]
    assert "output=atom" in asked[0]
    assert "ARKK" in {row[3] for row in edgar.company_tickers_mf(NOW)["data"]}
    nports = edgar.fund_filings("884394", NOW, frozenset({"NPORT-P"}))
    assert [r.accession for r in nports] == [SPY_NPORT]
    assert asked[2] == "https://data.sec.gov/submissions/CIK0000884394.json"
    # A second call within the day is served from the cache.
    edgar.series_filings("S000042977", "485BPOS", NOW)
    assert edgar.downloads == 3


# --- expense ratios -----------------------------------------------------------------------


def test_arkk_expense_ratio() -> None:
    # ARKK's fee table: management fee 0.75%, other expenses 0.00%, total 0.75%, tagged
    # oef:ExpensesOverAssets with scale -2 in context c2 (class C000133121). No waiver.
    assert parse_expense_ratio(prospectus("ARKK", ARKK_485), "C000133121") == Decimal("0.0075")


def test_net_ratio_wins_over_gross() -> None:
    # ARK DIET Q1 Buffer ETF (class C000264062) in the same filing: total 1.44%, waiver
    # 0.54%, net 0.90% (oef:NetExpensesOverAssets). The net ratio is what holders pay.
    assert parse_expense_ratio(prospectus("ARKK", ARKK_485), "C000264062") == Decimal("0.0090")


def test_qqq_expense_ratio() -> None:
    # QQQ became an open-end fund in December 2025 and now files N-1A fee XBRL: 0.18%.
    assert parse_expense_ratio(prospectus("QQQ", QQQ_485), "C000271435") == Decimal("0.0018")


def test_spy_prospectus_has_no_fee_xbrl() -> None:
    # SPY's table says "Total 0.0945%" in plain HTML, with no XBRL tags, so None.
    html = prospectus("SPY", SPY_485)
    assert "0.0945" in html
    assert parse_expense_ratio(html, "C000000000") is None
    assert parse_expense_ratio(html, "") is None


def test_other_class_or_no_class_is_none() -> None:
    html = prospectus("ARKK", ARKK_485)
    assert parse_expense_ratio(html, "C000271435") is None  # QQQ's class is not in it
    assert parse_expense_ratio(html, "") is None


def index(accession: str) -> list[FilingDoc]:
    return parse_index((PROSPECTUS / f"{accession}-index.html").read_text(encoding="utf-8"))


def test_latest_fee_arkk() -> None:
    filing = FilingRef(
        ARKK_485, ARKK.cik, "485BPOS", datetime(2026, 11, 24, 20, 7, 27, tzinfo=UTC), (), "", ""
    )
    sec = FakeSec(
        series={(ARKK.series_id, "485BPOS"): [filing]},
        indexes={ARKK_485: index(ARKK_485)},
        docs={(ARKK_485, "ea0312309-01_485bpos.htm"): prospectus("ARKK", ARKK_485)},
    )
    assert latest_fee(sec, ARKK, NOW) == Fee(
        symbol="ARKK",
        expense_ratio=Decimal("0.0075"),
        as_of=date(2026, 11, 24),
        accession=ARKK_485,
        source_url=filing.index_url,
    )


def test_latest_fee_qqq() -> None:
    filing = FilingRef(
        QQQ_485, QQQ.cik, "485BPOS", datetime(2025, 12, 19, 14, 30, tzinfo=UTC), (), "", ""
    )
    sec = FakeSec(
        series={(QQQ.series_id, "485BPOS"): [filing]},
        indexes={QQQ_485: index(QQQ_485)},
        docs={(QQQ_485, "tm2529177d1_485bpos.htm"): prospectus("QQQ", QQQ_485)},
    )
    fee = latest_fee(sec, QQQ, NOW)
    assert fee is not None
    assert (fee.expense_ratio, fee.as_of) == (Decimal("0.0018"), date(2025, 12, 19))


def test_latest_fee_spy_is_none_without_opening_the_prospectus() -> None:
    # SPY's 485BPOS index lists no EX-101 (XBRL) files, so the prospectus is never opened.
    sec = FakeSec(
        by_cik={SPY.cik: [ref(SPY_485, SPY.cik, "485BPOS", 26, month=1)]},
        indexes={SPY_485: index(SPY_485)},
    )
    assert latest_fee(sec, SPY, NOW) is None
    assert sec.opened == []


# --- OpenFIGI -----------------------------------------------------------------------------


RECORDED: list[dict[str, Any]] = json.loads(
    (FIX / "openfigi" / "mapping_response.json").read_text(encoding="utf-8")
)
RECORDED_IDS = [
    ("ID_CUSIP", "037833100"),
    ("ID_ISIN", "US0378331005"),
    ("ID_CUSIP", "50077B207"),
    ("ID_CUSIP", "023135106"),
    ("ID_CUSIP", "999999999"),
]


def figi_with(handler: Any) -> tuple[OpenFigi, list[float]]:
    slept: list[float] = []
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return OpenFigi(client, sleep=slept.append), slept


def test_recorded_answer() -> None:
    sent: list[Any] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json=RECORDED)

    figi, _ = figi_with(handler)
    assert figi.tickers(RECORDED_IDS) == {
        ("ID_CUSIP", "037833100"): "AAPL",
        ("ID_ISIN", "US0378331005"): "AAPL",
        ("ID_CUSIP", "50077B207"): "KTOS",
        ("ID_CUSIP", "023135106"): "AMZN",
        ("ID_CUSIP", "999999999"): None,  # {"error": "Invalid idValue format."}
    }
    assert sent[0][0] == {"idType": "ID_CUSIP", "idValue": "037833100", "exchCode": "US"}


def test_pick_ticker_rules() -> None:
    assert pick_ticker({"warning": "No identifier found."}) is None
    # The US composite wins over a single exchange; share classes get a dash.
    rows = [
        {"figi": "B2", "compositeFIGI": "B1", "ticker": "BRK/B", "exchCode": "UN"},
        {"figi": "B1", "compositeFIGI": "B1", "ticker": "BRK/B", "exchCode": "US"},
    ]
    assert pick_ticker({"data": rows}) == "BRK-B"
    # With no US row, a row that is its own composite is used.
    assert pick_ticker({"data": [{"figi": "X", "compositeFIGI": "X", "ticker": "SHEL"}]}) == "SHEL"
    assert pick_ticker({"data": [{"figi": "Y", "compositeFIGI": "X", "ticker": "Z"}]}) is None


def echo_handler(sizes: list[int]) -> Any:
    """Answers every job with a made-up ticker built from its value."""

    def handler(request: httpx.Request) -> httpx.Response:
        jobs = json.loads(request.content)
        sizes.append(len(jobs))
        return httpx.Response(
            200, json=[{"data": [{"ticker": "T" + j["idValue"], "exchCode": "US"}]} for j in jobs]
        )

    return handler


def test_batches_of_ten_and_repeats_asked_once() -> None:
    sizes: list[int] = []
    figi, slept = figi_with(echo_handler(sizes))
    ids = [("ID_CUSIP", f"{i:09d}") for i in range(23)]
    result = figi.tickers(ids + ids[:5])  # 5 repeats
    assert sizes == [10, 10, 3]
    assert len(result) == 23
    assert result[("ID_CUSIP", "000000022")] == "T000000022"
    assert slept == []


def test_stays_under_the_rate_limit() -> None:
    # 21 batches of 10: the 21st request must wait for the 60-second window (limit 20).
    sizes: list[int] = []
    figi, slept = figi_with(echo_handler(sizes))
    figi.tickers([("ID_CUSIP", f"{i:09d}") for i in range(210)])
    assert len(sizes) == 21
    assert len(slept) == 1 and 59 < slept[0] <= 60


def test_retries_once_after_429() -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        if len(calls) == 1:
            return httpx.Response(429, headers={"retry-after": "7"})
        return httpx.Response(200, json=RECORDED[:1])

    figi, slept = figi_with(handler)
    assert figi.tickers(RECORDED_IDS[:1]) == {("ID_CUSIP", "037833100"): "AAPL"}
    assert slept == [7.0]
    assert figi.requests == 2


def test_second_429_raises() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"ratelimit-reset": "30"})

    figi, slept = figi_with(handler)
    with pytest.raises(httpx.HTTPStatusError):
        figi.tickers(RECORDED_IDS[:1])
    assert slept == [30.0]


def test_client_names_no_person() -> None:
    agent = make_client().headers["User-Agent"]
    assert agent == "Tidings-worker/0.1"
    assert "@" not in agent
