"""Company names: the short name the news filter matches on, and a readable display name.

SEC writes many names in capitals with legal tags ("BANK OF AMERICA CORP /DE/"). The app
shows the S&P 500 list's name when there is one, and otherwise a cleaned-up SEC name.
"""

from __future__ import annotations

import re

# SPEC 9.3: words removed from the end of a name to get the short name. Compared without
# case and without trailing punctuation, so "Inc" and "Inc." are the same.
SHORT_NAME_SUFFIXES = frozenset(
    {"inc", "corp", "corporation", "co", "company", "ltd", "plc", "holdings", "group", "adr"}
)

# State-of-incorporation tags the SEC adds, like "/DE/" or "/MD/".
_STATE_TAG = re.compile(r"\s*/[A-Z]{2,3}/\s*")
# A part in brackets, like "(Class A)" in "Alphabet Inc. (Class A)".
_BRACKETS = re.compile(r"\s*\([^)]*\)")

# Short all-capital words that are ordinary words, not acronyms, when title-casing SEC names.
_SMALL_WORDS = frozenset(
    {"INC", "CO", "CORP", "LTD", "PLC", "LLC", "LP", "COM", "AND", "THE", "OF", "NEW", "FOR",
     "ONE", "OIL", "GAS", "DR", "BIO", "INTL", "SA", "NV", "AG", "SE", "ETF", "ETN"}
)  # fmt: skip
# These stay in capitals even though they are short words above.
_KEEP_UPPER = frozenset({"ETF", "ETN", "SA", "NV", "AG", "SE", "LLC", "LP", "PLC", "SPDR"})


def strip_state_tag(name: str) -> str:
    """'BANK OF AMERICA CORP /DE/' -> 'BANK OF AMERICA CORP'."""
    return _STATE_TAG.sub(" ", name).strip()


def short_name(name: str) -> str:
    """Name with legal suffixes, share classes and a leading "The" removed (SPEC 9.3).

    short_name("Apple Inc.") == "Apple"
    short_name("The Coca-Cola Company") == "Coca-Cola"
    short_name("Alphabet Inc. (Class A)") == "Alphabet"
    short_name("JPMorgan Chase & Co.") == "JPMorgan Chase"
    """
    cleaned = _BRACKETS.sub("", strip_state_tag(name))
    words = cleaned.replace(",", " ").split()
    if len(words) > 1 and words[0].lower() == "the":
        words = words[1:]
    # Drop suffixes from the end only, so "Group" inside "Group 1 Automotive" stays.
    while len(words) > 1:
        last = words[-1].rstrip(".").lower()
        if last in SHORT_NAME_SUFFIXES or last == "&":
            words.pop()
        elif len(words) > 2 and words[-2].lower() == "class" and len(last) == 1:
            words = words[:-2]  # "Class A", "Class B"
        else:
            break
    return " ".join(words)


def _title_word(word: str) -> str:
    """Title-case one all-capital word, keeping short acronyms like IBM."""
    letters = re.sub(r"[^A-Z]", "", word)  # "INC." -> "INC", so punctuation does not matter
    if letters in _KEEP_UPPER:
        return word
    if 0 < len(letters) <= 3 and letters not in _SMALL_WORDS:
        return word  # likely an acronym: IBM, AMC, US
    # Capitalize each part split by - or ' so "COCA-COLA" becomes "Coca-Cola".
    return re.sub(r"[A-Za-z]+", lambda m: m.group(0).capitalize(), word)


def display_name(name: str) -> str:
    """A readable name from an SEC name.

    display_name("BANK OF AMERICA CORP /DE/") == "Bank of America Corp"
    display_name("Apple Inc.") == "Apple Inc."  (names with lowercase letters are kept)
    """
    cleaned = strip_state_tag(name)
    if any(ch.islower() for ch in cleaned):
        return cleaned
    words = [_title_word(w) for w in cleaned.split()]
    # Joining words read better in lowercase inside a name: "Bank of America".
    return " ".join(
        w.lower() if i > 0 and w.lower() in ("of", "and", "the", "for") else w
        for i, w in enumerate(words)
    )
