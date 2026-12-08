"""Text of 8-K and 6-K filings, cleaned for summaries (SPEC 8.2).

A filing is several documents: the main form plus attachments (exhibits). The text the LLM
summarizes is a list of paragraphs, numbered so the summary can cite them (SPEC 9.4).

What is removed:
- Inline XBRL's hidden data block at the top of modern filings, and anything hidden.
- The cover page: everything before the first "Item" heading of an 8-K, and the 6-K cover
  (the form header and its check boxes).
- The signature block, the exhibit index and Item 9.01 (a list of attachments).
- Forward-looking-statement disclaimers and "About the company" blurbs at the end of press
  releases.

When the main document only says "see Exhibit 99.1" (common for results and press
releases), the first EX-99 attachment is added after it.
"""

from __future__ import annotations

import re
import warnings
from dataclasses import dataclass

from bs4 import BeautifulSoup, NavigableString, Tag, XMLParsedAsHTMLWarning

EXCERPT_CHARS = 20_000  # filings.text_excerpt keeps the first 20,000 characters (SPEC 7)
SHORT_MAIN = 800  # a main document shorter than this "points to" its exhibit

BLOCK_TAGS = {
    "p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table", "section",
    "blockquote", "ul", "ol", "dt", "dd",
}  # fmt: skip

ITEM_RE = re.compile(r"^item\s*(\d{1,2}\.\d{2})\b", re.IGNORECASE)
SIGNATURE_RE = re.compile(r"^signatures?\.?$", re.IGNORECASE)
# The sentence that opens every signature block.
SIGNED_RE = re.compile(r"^pursuant to the requirements of the securities exchange act", re.I)
# A table-of-contents entry ends with its page number: "ITEM 8.01. OTHER EVENTS. 3".
TOC_ENTRY_RE = re.compile(r"\s\d{1,3}$")
EXHIBIT_INDEX_RE = re.compile(r"^(exhibit index|index to exhibits)\.?$", re.IGNORECASE)
TAIL_RE = re.compile(
    r"^(forward[- ]looking statements?|cautionary (note|statement)s?\b|safe harbor\b"
    r"|about [A-Z][\w&.,' -]{1,60}$)",
    re.IGNORECASE,
)
# Lines from the 8-K and 6-K cover pages.
# Lines from the 8-K and 6-K cover pages. Phrases that can also appear inside a real
# sentence ("...furnishes the Securities and Exchange Commission with...") only count when
# they are the whole line.
COVER_RE = re.compile(
    r"(indicate by check mark|securities registered pursuant|commission file number"
    r"|\(exact name of registrant|pursuant to rule 13a-16|regulation s-t rule"
    r"|^form 20-f|^form 40-f|^(united states )?securities and exchange commission$"
    r"|^washington, d\.?c\.?( 20549)?$|^table of contents$|^report of foreign private issuer"
    r"|^form 6-k$|^signatures?$|^index to exhibits$)",
    re.IGNORECASE,
)
CHECKBOX_ONLY = re.compile(r"^[\s☐☒þo¨x]*$")
# Page numbers, lone exhibit labels and file names left over from the attachment header.
NOISE_RE = re.compile(
    r"^(\d{1,3}|page \d+( of \d+)?|ex-\d+(\.\d+)?|exhibit \d+(\.\d+)?|[\w.-]+\.html?"
    r"|table of contents)$",
    re.IGNORECASE,
)
# Each attachment inside a filing's .htm can start with SEC's own header lines
# (<TYPE>EX-99.1, <SEQUENCE>2, <FILENAME>...). They are not part of the document.
SGML_HEADER_RE = re.compile(
    r"^<(DOCUMENT|TYPE|SEQUENCE|FILENAME|DESCRIPTION|TEXT)>[^\n]*$", re.MULTILINE
)
# Marks a block boundary. A real newline cannot be used, because filings also put newlines
# inside sentences ("The\nfollowing information ...").
BREAK = "\u2029"


@dataclass(frozen=True)
class FilingDoc:
    seq: str
    description: str
    document: str  # file name inside the filing folder
    type: str  # "8-K", "EX-99.1", "GRAPHIC" ...


def parse_index(html: str) -> list[FilingDoc]:
    """The documents listed on a filing's "-index.html" page, in order."""
    soup = BeautifulSoup(html, "lxml")
    docs = []
    for tr in soup.select("table.tableFile tr"):
        cells = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
        if len(cells) >= 4 and cells[2]:
            docs.append(FilingDoc(cells[0], cells[1], cells[2].split(" ")[0], cells[3]))
    return docs


def first_exhibit(docs: list[FilingDoc]) -> FilingDoc | None:
    """The first EX-99 attachment that is a web page. Infosys labels its press releases
    "EX-99.1 CHARTER" and the like, so only the start of the type is checked."""
    for d in docs:
        if d.type.upper().startswith("EX-99") and d.document.lower().endswith((".htm", ".html")):
            return d
    return None


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()


def html_to_paragraphs(html: str, *, drop_repeats: bool = True) -> list[str]:
    """Visible text, one paragraph per block element, whitespace collapsed. With
    `drop_repeats`, a short line seen before (a heading repeated from the contents) is left
    out."""
    # 8-K files are XHTML; reading them with the HTML parser is what we want, so the
    # "looks like XML" warning is noise.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", XMLParsedAsHTMLWarning)
        soup = BeautifulSoup(SGML_HEADER_RE.sub("", html), "lxml")
    for tag in soup(["script", "style", "head", "title"]):
        tag.decompose()
    for tag in soup.find_all(re.compile(r"^ix:header$", re.IGNORECASE)):
        tag.decompose()
    for tag in soup.find_all(style=re.compile(r"display\s*:\s*none", re.IGNORECASE)):
        if isinstance(tag, Tag):
            tag.decompose()
    # Mark block boundaries; table cells are joined by spaces on one line.
    for tag in soup.find_all(True):
        if not isinstance(tag, Tag):
            continue
        name = tag.name.lower()
        if name in BLOCK_TAGS:
            tag.insert_before(NavigableString(BREAK))
            tag.insert_after(NavigableString(BREAK))
        elif name in ("td", "th"):
            tag.insert_after(NavigableString(" "))
    out: list[str] = []
    seen_short: set[str] = set()
    for line in (_clean(x) for x in soup.get_text("").split(BREAK)):
        if not line or CHECKBOX_ONLY.match(line) or NOISE_RE.match(line):
            continue
        if drop_repeats and len(line) < 120:
            # Headings often repeat (once in the contents, once above the text).
            key = line.lower()
            if key in seen_short:
                continue
            seen_short.add(key)
        out.append(line)
    return out


def _cut_tail(paras: list[str]) -> list[str]:
    """Stop at the signature block, the exhibit index or end-of-release boilerplate."""
    for i, p in enumerate(paras):
        if (
            SIGNATURE_RE.match(p)
            or SIGNED_RE.match(p)
            or EXHIBIT_INDEX_RE.match(p)
            or TAIL_RE.match(p)
        ):
            return paras[:i]
    return paras


def _drop_item(paras: list[str], item: str) -> list[str]:
    """Remove one Item's section (its heading up to the next Item heading)."""
    out, skipping = [], False
    for p in paras:
        m = ITEM_RE.match(p)
        if m:
            skipping = m.group(1) == item
        if not skipping:
            out.append(p)
    return out


def eight_k_paragraphs(html: str) -> list[str]:
    """The Item sections of an 8-K's main document, without 9.01 (the exhibit list)."""
    paras = [
        p for p in html_to_paragraphs(html) if not (ITEM_RE.match(p) and TOC_ENTRY_RE.search(p))
    ]
    start = next((i for i, p in enumerate(paras) if ITEM_RE.match(p)), 0)
    return _drop_item(_cut_tail(paras[start:]), "9.01")


def six_k_paragraphs(html: str) -> list[str]:
    """A 6-K's main document without its cover page lines."""
    paras = html_to_paragraphs(html)
    # The cover ends at the last "Regulation S-T Rule 101(b)(7)" check box, when present.
    last_cover = max((i for i, p in enumerate(paras) if "101(b)(7)" in p), default=-1)
    body = paras[last_cover + 1 :]
    # The contents list near the top repeats "SIGNATURES", so the 6-K is cut at the sentence
    # that opens the real signature block, before the cover lines are dropped.
    cut = next((i for i, p in enumerate(body) if SIGNED_RE.match(p)), len(body))
    return [p for p in body[:cut] if not COVER_RE.search(p)]


def exhibit_paragraphs(html: str) -> list[str]:
    """A press release attachment, without its disclaimer and company blurb."""
    return _cut_tail(html_to_paragraphs(html))


def combine(main: list[str], exhibit: list[str] | None) -> list[str]:
    """Main text, plus the exhibit when the main text is short, cut to the excerpt size."""
    paras = list(main)
    if exhibit and sum(len(p) for p in main) < SHORT_MAIN:
        paras += exhibit
    out, total = [], 0
    for p in paras:
        if total + len(p) > EXCERPT_CHARS:
            break
        out.append(p)
        total += len(p) + 2  # the paragraphs are stored joined by a blank line
    return out


def to_excerpt(paras: list[str]) -> str:
    """How paragraphs are stored in filings.text_excerpt: separated by a blank line."""
    return "\n\n".join(paras)


def from_excerpt(text: str) -> list[str]:
    return [p for p in text.split("\n\n") if p.strip()]


def items_in_text(paras: list[str]) -> list[str]:
    """8-K item numbers found in the headings, like ['5.02', '9.01']."""
    return [m.group(1) for p in paras if (m := ITEM_RE.match(p))]
