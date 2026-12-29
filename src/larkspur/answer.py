"""The answer contract: every response is exactly one of five states, each with its own rules."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class State(str, Enum):
    answered = "answered"
    ambiguous_wording = "ambiguous_wording"
    cross_border_conflict = "cross_border_conflict"
    outside_authority = "outside_authority"
    no_source = "no_source"


ROUTES = {
    State.answered: None,
    State.ambiguous_wording: "senior_handler",
    State.cross_border_conflict: "compliance",
    State.outside_authority: "senior_handler",
    State.no_source: None,
}


class Citation(BaseModel):
    chunk_id: str
    quote: str = Field(description="Verbatim span from the cited clause")
    country: str | None = None
    title: str | None = None


class Usage(BaseModel):
    input_tokens: int = 0
    cached_input_tokens: int = 0
    output_tokens: int = 0
    cost_eur: float = 0.0


class Answer(BaseModel):
    request_id: str
    state: State
    text: str
    citations: list[Citation] = []
    route_to: str | None = None
    reasons: list[str] = []          # machine-readable why: e.g. "decision_requested", "citation_invalid"
    model: str
    prompt_version: str
    usage: Usage = Usage()
    latency_ms: int = 0
