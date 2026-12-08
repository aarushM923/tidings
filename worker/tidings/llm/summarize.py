"""Ask the LLM, check the answer, retry once, else fall back (SPEC 9.4).

On a failed check the prompt is sent again with the reason appended. If the second answer
also fails, the caller's template text is used and the failure is logged. Either way the
event records what happened in llm_meta: model, prompt version, cited ids, an input hash,
and whether the fallback was used.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from typing import Any

from tidings.llm.client import LLM, LLMError
from tidings.llm.grounding import GroundingError, Rules, TooLongError, check, parse_answer

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Summary:
    text: str
    source_ids: list[int]  # 1-based, into the sources passed in
    fallback: bool
    meta: dict[str, Any]


def input_hash(prompt: str) -> str:
    """Short fingerprint of the exact prompt, so an unchanged input is not sent again."""
    return hashlib.sha256(prompt.encode()).hexdigest()[:16]


def summarize(
    llm: LLM | None,
    prompt: str,
    *,
    prompt_version: str,
    sources: list[str],
    facts: list[str],
    rules: Rules,
    fallback: str,
) -> Summary:
    meta: dict[str, Any] = {
        "model": llm.model if llm else None,
        "prompt_version": prompt_version,
        "input_hash": input_hash(prompt),
    }
    if llm is None:
        # No LLM configured (no key): use the template, and say so.
        return Summary(fallback, [], True, {**meta, "fallback": True, "error": "no LLM"})

    asked = prompt
    error = ""
    for attempt in (1, 2):
        try:
            answer = parse_answer(llm.complete(asked))
            check(answer, sources, facts, rules)
        except (GroundingError, LLMError) as e:
            error = str(e)
            log.info("LLM answer rejected (try %d of 2, %s): %s", attempt, prompt_version, error)
            asked = f"{prompt}\n\nYour previous answer was rejected: {error} Try again."
            if isinstance(e, TooLongError):
                # Models count words loosely; asking for the limit again tends to land a word
                # or two over it. Three quarters of the limit leaves room.
                asked += f" Use at most {rules.max_words * 3 // 4} words."
            continue
        ids = sorted(set(answer.source_ids))
        return Summary(
            answer.text.strip(), ids, False, {**meta, "source_ids": ids, "fallback": False}
        )
    log.warning("LLM fallback used for %s: %s", prompt_version, error)
    return Summary(fallback, [], True, {**meta, "source_ids": [], "fallback": True, "error": error})
