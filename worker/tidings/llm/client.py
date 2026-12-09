"""The one LLM the worker talks to (SPEC 5, 9.4), plus a fake for tests.

Every call asks for JSON shaped {"text": string, "source_ids": [int]}. The live client uses
the API's structured outputs (a JSON schema in output_config), so the answer is always
well-formed JSON; whether it is *true to its sources* is checked separately in grounding.py.

The model is DEFAULT_MODEL below (Haiku-class) unless LLM_MODEL says otherwise. SPEC 9.4
asks for temperature 0, but the current models and SDK do not accept one; see DECISIONS.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

DEFAULT_MODEL = "claude-haiku-5-5"
MAX_TOKENS = 2048  # answers are one or two sentences; the rest is room for thinking

ANSWER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "text": {"type": "string"},
        "source_ids": {"type": "array", "items": {"type": "integer"}},
    },
    "required": ["text", "source_ids"],
    "additionalProperties": False,
}


class LLMError(RuntimeError):
    """The call failed or was refused. The caller falls back to template text."""


class LLM(Protocol):
    model: str

    def complete(self, prompt: str) -> str:
        """Send one prompt, return the raw JSON text of the answer."""
        ...


class AnthropicLLM:
    def __init__(self, api_key: str, model: str | None = None) -> None:
        import anthropic  # imported here so tests and jobs without an LLM never load it

        self.model = model or DEFAULT_MODEL
        self._client = anthropic.Anthropic(api_key=api_key, max_retries=2, timeout=60.0)
        self.input_tokens = 0
        self.output_tokens = 0

    def complete(self, prompt: str) -> str:
        import anthropic

        try:
            response = self._client.messages.create(
                model=self.model,
                max_tokens=MAX_TOKENS,
                messages=[{"role": "user", "content": prompt}],
                # Low effort: a one-sentence answer from short inputs needs little thinking.
                output_config={
                    "effort": "low",
                    "format": {"type": "json_schema", "schema": ANSWER_SCHEMA},
                },
            )
        except anthropic.APIError as e:
            raise LLMError(f"LLM call failed: {type(e).__name__}") from e
        self.input_tokens += response.usage.input_tokens
        self.output_tokens += response.usage.output_tokens
        if response.stop_reason == "refusal":
            raise LLMError("LLM declined to answer")
        if response.stop_reason == "max_tokens":
            raise LLMError("LLM answer was cut off")
        for block in response.content:
            if block.type == "text":
                return block.text
        raise LLMError("LLM answer had no text")


@dataclass
class FakeLLM:
    """Returns canned answers in order, or answers from a function of the prompt.

    Canned answers are raw strings, so a test can return invalid JSON, a missing source id
    or a made-up number and check the retry and fallback paths (SPEC 14).
    """

    answers: list[str] = field(default_factory=list)
    responder: Callable[[str], str] | None = None
    model: str = "fake-llm"
    prompts: list[str] = field(default_factory=list)

    def complete(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if self.responder is not None:
            return self.responder(prompt)
        if not self.answers:
            raise LLMError("FakeLLM has no more answers")
        return self.answers.pop(0)
