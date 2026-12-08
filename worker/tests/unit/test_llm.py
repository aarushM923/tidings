"""Grounding check and the retry/fallback path (SPEC 9.4, 14). FakeLLM only, never the API."""

from __future__ import annotations

import json

import pytest

from tidings.llm.client import FakeLLM
from tidings.llm.grounding import Answer, GroundingError, Rules, check, numbers_in
from tidings.llm.prompts import NO_NEWS, PRICE_WHY_V1, price_why_prompt
from tidings.llm.summarize import summarize

HEADLINES = [
    "Apple cuts holiday iPhone forecast by 5% on weak China demand",
    "Apple names new head of retail",
]
FACTS = ["Apple (AAPL) is down 6.2% today at $345.87, previous close $368.70."]
PRICE_RULES = Rules(max_words=25, allow_empty_for=NO_NEWS)


def ans(text: str, ids: list[int]) -> str:
    return json.dumps({"text": text, "source_ids": ids})


# --- the check -----------------------------------------------------------------------------


def test_grounded_answer_passes() -> None:
    a = Answer(
        text="Apple cut its holiday iPhone forecast by 5% on weak China demand.", source_ids=[1]
    )
    check(a, HEADLINES, FACTS, PRICE_RULES)


def test_citing_a_missing_source_is_rejected() -> None:
    a = Answer(text="Apple cut its iPhone forecast.", source_ids=[3])
    with pytest.raises(GroundingError, match=r"source_ids \[3\] do not exist"):
        check(a, HEADLINES, FACTS, PRICE_RULES)


def test_made_up_number_is_rejected() -> None:
    # 8% is in neither the cited headline nor the facts.
    a = Answer(text="Apple cut its iPhone forecast by 8%.", source_ids=[1])
    with pytest.raises(GroundingError, match="number 8"):
        check(a, HEADLINES, FACTS, PRICE_RULES)


def test_number_from_an_uncited_source_is_rejected() -> None:
    # 5 is only in headline 1, but the answer cites headline 2.
    a = Answer(text="Apple's forecast is 5% lower.", source_ids=[2])
    with pytest.raises(GroundingError, match="number 5"):
        check(a, HEADLINES, FACTS, PRICE_RULES)


def test_numbers_from_the_facts_are_allowed() -> None:
    a = Answer(text="Apple is down 6.2% to $345.87 after a forecast cut.", source_ids=[1])
    check(a, HEADLINES, FACTS, PRICE_RULES)


def test_empty_citations_only_for_the_no_news_sentence() -> None:
    check(Answer(text=NO_NEWS, source_ids=[]), HEADLINES, FACTS, PRICE_RULES)
    with pytest.raises(GroundingError, match="source_ids is empty"):
        check(
            Answer(text="Apple fell on weak demand.", source_ids=[]), HEADLINES, FACTS, PRICE_RULES
        )


def test_too_long_is_rejected() -> None:
    text = "Apple " + "word " * 30
    with pytest.raises(GroundingError, match="limit is 25"):
        check(Answer(text=text, source_ids=[2]), HEADLINES, FACTS, PRICE_RULES)


def test_banned_words_and_marks_are_rejected() -> None:
    with pytest.raises(GroundingError, match="plunged"):
        check(Answer(text="Apple plunged.", source_ids=[1]), HEADLINES, FACTS, PRICE_RULES)
    with pytest.raises(GroundingError, match="exclamation"):
        check(Answer(text="Apple fell!", source_ids=[1]), HEADLINES, FACTS, PRICE_RULES)


def test_big_number_words_match_digits() -> None:
    source = ["completed an offering of $13,000,000,000 of notes due 2032"]
    a = Answer(text="Amazon sold $13 billion of notes due 2032.", source_ids=[1])
    check(a, source, [], Rules(max_words=45))
    assert numbers_in("$1.5 billion") == {numbers_in("1.5").pop(), numbers_in("1500000000").pop()}


def test_letters_glued_to_digits_are_not_numbers() -> None:
    # Q1, 8-K and 10b5-1 are names, not amounts to check.
    assert numbers_in("Q1 results in an 8-K") == set()


# --- retry and fallback ----------------------------------------------------------------------


def run(llm: FakeLLM) -> object:
    prompt = price_why_prompt("Apple", "AAPL", "down", "6.2", HEADLINES)
    return summarize(
        llm,
        prompt,
        prompt_version=PRICE_WHY_V1,
        sources=HEADLINES,
        facts=FACTS,
        rules=PRICE_RULES,
        fallback="AAPL is down 6.2% today.",
    )


def test_good_first_answer() -> None:
    llm = FakeLLM([ans("Apple cut its holiday iPhone forecast on weak China demand.", [1])])
    s = run(llm)
    assert s.text.startswith("Apple cut")  # type: ignore[attr-defined]
    assert s.fallback is False  # type: ignore[attr-defined]
    assert s.meta["prompt_version"] == "PRICE_WHY_V1"  # type: ignore[attr-defined]
    assert s.meta["source_ids"] == [1]  # type: ignore[attr-defined]
    assert len(llm.prompts) == 1


def test_retry_after_invalid_json_then_success() -> None:
    llm = FakeLLM(["not json", ans("Apple cut its holiday iPhone forecast.", [1])])
    s = run(llm)
    assert s.fallback is False  # type: ignore[attr-defined]
    assert len(llm.prompts) == 2
    assert "previous answer was rejected" in llm.prompts[1]


def test_two_bad_answers_use_the_fallback() -> None:
    # A missing source id, then an invented number.
    llm = FakeLLM([ans("Apple cut its forecast.", [7]), ans("Apple fell 9% on the cut.", [1])])
    s = run(llm)
    assert s.text == "AAPL is down 6.2% today."  # type: ignore[attr-defined]
    assert s.fallback is True  # type: ignore[attr-defined]
    assert "number 9" in s.meta["error"]  # type: ignore[attr-defined]


def test_no_llm_uses_the_fallback() -> None:
    prompt = price_why_prompt("Apple", "AAPL", "down", "6.2", HEADLINES)
    s = summarize(
        None, prompt, prompt_version=PRICE_WHY_V1, sources=HEADLINES, facts=FACTS,
        rules=PRICE_RULES, fallback="fallback",
    )  # fmt: skip
    assert (s.text, s.fallback) == ("fallback", True)


def test_prompt_follows_the_spec_text() -> None:
    p = price_why_prompt("Apple", "AAPL", "down", "6.2", HEADLINES)
    assert p.startswith(
        "You explain stock moves to busy investors. Apple (AAPL) is down 6.2% today."
    )
    assert "[1] Apple cuts holiday iPhone forecast" in p


def test_short_scales_are_checked() -> None:
    # "$4.5M" is 4,500,000, so a source saying "$4,500,000" backs it, and "$9M" is not backed.
    source = ["sold shares worth $4,500,000"]
    check(
        Answer(text="The CFO sold $4.5M of shares.", source_ids=[1]),
        source,
        [],
        Rules(max_words=45),
    )
    with pytest.raises(GroundingError, match="number 9"):
        check(
            Answer(text="The CFO sold $9M of shares.", source_ids=[1]),
            source,
            [],
            Rules(max_words=45),
        )
    assert numbers_in("under a 10b5-1 plan") == set()


def test_too_long_retry_asks_for_a_margin() -> None:
    long_text = "Apple cut its holiday iPhone forecast " + "on weak demand " * 8
    llm = FakeLLM([ans(long_text, [1]), ans("Apple cut its holiday iPhone forecast.", [1])])
    s = run(llm)
    assert s.fallback is False  # type: ignore[attr-defined]
    # 25 words is the limit for a price reason; the retry asks for 18.
    assert llm.prompts[1].endswith("Use at most 18 words.")
