"""Claude adapter for comparison evals only. The product path uses openai_client.py.

Same system prompt, user message and answer schema as the OpenAI adapter. Choices (Claude docs checked 2026-12-29):
  * Structured outputs (output_config.format): JSON in our schema when stop_reason is end_turn. A refusal,
    a cut-off reply or schema_enforcement_failed is billed, so it is counted and becomes no_source with a note.
  * No `thinking` parameter: these models think adaptively by default. Effort is set explicitly ("low",
    as for the OpenAI models). The two vendors' "low" are not the same amount of work.
  * max_tokens is at least MIN_MAX_TOKENS: it also counts thinking, and structured outputs need headroom.
  * No server-side fallback model: a fallback answer would be scored as the model under test.
  * No prompt caching: the OpenAI runs had no cache hits either, so costs compare like with like.
  * metadata.user_id: the same hash of the user id, never the id itself.

Needs `uv sync --group compare`, and `ant auth login` or ANTHROPIC_API_KEY.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from .model import ModelError, ModelRequest, ModelResult, parse_json
from .openai_client import ANSWER_SCHEMA, safety_id

MIN_MAX_TOKENS = 2048


@dataclass
class ClaudeModel:
    model: str
    effort: str = "low"
    client: object = None
    timeout: float = 60.0
    max_retries: int = 2
    last_raw: dict = field(default_factory=dict, repr=False)

    def __post_init__(self):
        if self.client is None:
            from anthropic import Anthropic
            self.client = Anthropic(timeout=self.timeout, max_retries=self.max_retries)

    @property
    def name(self) -> str:
        return self.model

    def build_params(self, req: ModelRequest) -> dict:
        p = {
            "model": self.model,
            "max_tokens": max(req.max_output_tokens, MIN_MAX_TOKENS),
            "system": req.system,
            "messages": [{"role": "user", "content": req.user_message()}],
            "output_config": {"effort": self.effort, "format": {"type": "json_schema", "schema": ANSWER_SCHEMA}},
        }
        if req.user_sub:
            p["metadata"] = {"user_id": safety_id(req.user_sub)}
        return p

    def complete(self, req: ModelRequest) -> ModelResult:
        t0 = time.monotonic()
        try:
            resp = self.client.messages.create(**self.build_params(req))
        except Exception as e:  # SDK errors after its own retries (rate limit, timeout, 5xx, 4xx)
            raise ModelError(f"{type(e).__name__}: {str(e)[:200]}") from e

        u = resp.usage
        cached = getattr(u, "cache_read_input_tokens", 0) or 0
        written = getattr(u, "cache_creation_input_tokens", 0) or 0
        tokens = dict(input_tokens=u.input_tokens + cached + written,   # Claude's input_tokens excludes cache
                      cached_input_tokens=cached, output_tokens=u.output_tokens)   # includes thinking (billed)
        self.last_raw = {"id": getattr(resp, "id", None), "stop_reason": resp.stop_reason,
                         "latency_ms": int((time.monotonic() - t0) * 1000)}

        if resp.stop_reason != "end_turn":
            note = "model_refusal" if resp.stop_reason == "refusal" else f"model_incomplete:{resp.stop_reason}"
            return ModelResult(data={"state": "no_source", "answer": "", "citations": []}, model=self.model,
                               notes=[note], **tokens)
        texts = [b.text for b in resp.content if b.type == "text"]
        if not texts:
            raise ModelError("response has no output text")
        return ModelResult(data=parse_json(texts[-1]), model=self.model, **tokens)
