"""OpenAI adapter: Responses API for answers, Embeddings API for retrieval.

Choices (OpenAI docs checked 2026-12-21):
  * Structured Outputs in strict mode: the reply is always valid JSON in our schema, or a refusal, or an
    incomplete response. All three are handled; none is trusted further than assistant.py validates it.
  * store=False: OpenAI does not keep the response as application state.
  * No temperature: support on the gpt-6 family is not documented; reasoning effort is set instead
    ("low" is accepted by every model we test; gpt-6.2-sol and gpt-6.3-astra reject "none").
  * No cache parameters: caching is on by default; the parameter names changed with GPT-5.6. Our fixed
    prefix (system prompt) is below the 1,024-token minimum, so expect no cache hits; we measure, not assume.
  * safety_identifier: a hash of the user id, never the id itself or any name.
  * Bounded retries (SDK max_retries) and a timeout; no retry loops of our own.
  * service_tier="flex" (evals only): Batch prices on a synchronous call. Docs 2026-12-21: supported on
    gpt-6-luna and gpt-6.1-terra, not on gpt-6.2-sol or gpt-6.3-astra; a 429 flex_unavailable attempt is
    not billed. We never fall back to Standard silently: that changes the price, so it needs the caller.
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field

from .model import ModelError, ModelRequest, ModelResult, parse_json

ANSWER_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["state", "answer", "citations"],
    "properties": {
        "state": {"type": "string",
                  "enum": ["answered", "ambiguous_wording", "no_source", "outside_authority"]},
        "answer": {"type": "string"},
        "citations": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["chunk_id", "quote"],
                "properties": {"chunk_id": {"type": "string"}, "quote": {"type": "string"}},
            },
        },
    },
}

TEXT_FORMAT = {"format": {"type": "json_schema", "name": "larkspur_answer", "schema": ANSWER_SCHEMA,
                          "strict": True}}


def safety_id(sub: str) -> str:
    return hashlib.sha256(f"larkspur:{sub}".encode()).hexdigest()[:32]


def _client(client=None, *, timeout: float = 30.0, max_retries: int = 2):
    if client is not None:
        return client
    from openai import OpenAI
    return OpenAI(timeout=timeout, max_retries=max_retries)


@dataclass
class OpenAIModel:
    model: str
    effort: str | None = "low"
    service_tier: str | None = None      # None = account default (Standard); "flex" for evals
    client: object = None
    timeout: float = 30.0
    max_retries: int = 2
    last_raw: dict = field(default_factory=dict, repr=False)

    def __post_init__(self):
        self.client = _client(self.client, timeout=self.timeout, max_retries=self.max_retries)

    @property
    def name(self) -> str:
        return self.model

    def build_params(self, req: ModelRequest) -> dict:
        p = {
            "model": self.model,
            "instructions": req.system,
            "input": req.user_message(),
            "max_output_tokens": req.max_output_tokens,
            "store": False,
            "text": TEXT_FORMAT,
        }
        if self.effort:
            p["reasoning"] = {"effort": self.effort}
        if req.user_sub:
            p["safety_identifier"] = safety_id(req.user_sub)
        if self.service_tier:
            p["service_tier"] = self.service_tier
        return p

    def complete(self, req: ModelRequest) -> ModelResult:
        t0 = time.monotonic()
        try:
            resp = self.client.responses.create(**self.build_params(req))
        except Exception as e:  # SDK errors (rate limit, flex_unavailable, timeout, 5xx after retries, 4xx)
            code = getattr(e, "code", None)
            raise ModelError(f"{type(e).__name__}{f' [{code}]' if code else ''}: {str(e)[:200]}") from e
        latency_ms = int((time.monotonic() - t0) * 1000)

        usage = getattr(resp, "usage", None)
        details = getattr(usage, "input_tokens_details", None)
        tokens = dict(
            input_tokens=getattr(usage, "input_tokens", 0) or 0,
            cached_input_tokens=getattr(details, "cached_tokens", 0) or 0,
            output_tokens=getattr(usage, "output_tokens", 0) or 0,   # includes reasoning tokens (billed)
        )
        reasoning = getattr(getattr(usage, "output_tokens_details", None), "reasoning_tokens", 0) or 0
        self.last_raw = {"id": getattr(resp, "id", None), "status": getattr(resp, "status", None),
                         "reasoning_tokens": reasoning, "latency_ms": latency_ms}

        status = getattr(resp, "status", "completed")
        if status == "incomplete":
            reason = getattr(getattr(resp, "incomplete_details", None), "reason", "unknown")
            return ModelResult(data={"state": "no_source", "answer": "", "citations": []}, model=self.model,
                               notes=[f"model_incomplete:{reason}"], **tokens)
        if status not in ("completed", None):
            raise ModelError(f"response status {status}")

        discounted = getattr(resp, "service_tier", None) == "flex" or self.service_tier == "flex"
        tokens["discounted"] = discounted
        texts, refusal = [], None
        for item in getattr(resp, "output", []) or []:
            if getattr(item, "type", None) != "message":
                continue
            for c in getattr(item, "content", []) or []:
                if getattr(c, "type", None) == "output_text":
                    texts.append(c.text)
                elif getattr(c, "type", None) == "refusal":
                    refusal = getattr(c, "refusal", "") or "refused"
        if refusal is not None:
            return ModelResult(data={"state": "no_source", "answer": "", "citations": []}, model=self.model,
                               notes=["model_refusal"], **tokens)
        if not texts:
            raise ModelError("response has no output text")
        return ModelResult(data=parse_json("".join(texts)), model=self.model, **tokens)


@dataclass
class OpenAIEmbedder:
    model: str = "text-embedding-3-small"
    dimensions: int = 512
    client: object = None
    batch_size: int = 256          # API allows up to 2,048 inputs and 300k tokens per request
    tokens_used: int = 0

    def __post_init__(self):
        self.client = _client(self.client)

    @property
    def name(self) -> str:
        return f"openai:{self.model}:{self.dimensions}"

    @property
    def dim(self) -> int:
        return self.dimensions

    def embed(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for i in range(0, len(texts), self.batch_size):
            batch = texts[i:i + self.batch_size]
            try:
                r = self.client.embeddings.create(model=self.model, input=batch, dimensions=self.dimensions)
            except Exception as e:
                raise ModelError(f"embeddings failed: {type(e).__name__}: {str(e)[:200]}") from e
            self.tokens_used += getattr(getattr(r, "usage", None), "total_tokens", 0) or 0
            out.extend(d.embedding for d in sorted(r.data, key=lambda d: d.index))
        return out
