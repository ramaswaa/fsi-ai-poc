"""Claude adapter (comparison evals only), tested against a fake client. Free; the SDK is not needed."""

from types import SimpleNamespace as NS

import pytest

from larkspur.claude_client import MIN_MAX_TOKENS, ClaudeModel
from larkspur.model import ModelError, RecordingModel, ReplayModel
from larkspur.openai_client import ANSWER_SCHEMA, safety_id
from larkspur.pricing import cost_eur
from test_openai_adapter import GOOD, REQ

MODEL = "claude-sonnet-5-6"


class FakeClient:
    def __init__(self, text=GOOD, *, stop="end_turn", exc=None, cached=0):
        content = [NS(type="thinking", thinking="")] + ([NS(type="text", text=text)] if text is not None else [])
        self.resp = NS(id="msg_1", stop_reason=stop, content=content,
                       usage=NS(input_tokens=900, output_tokens=120, cache_read_input_tokens=cached,
                                cache_creation_input_tokens=0))
        self.exc, self.params = exc, []
        self.messages = NS(create=self._create)

    def _create(self, **params):
        self.params.append(params)
        if self.exc:
            raise self.exc
        return self.resp


def test_request_matches_the_openai_request_in_content():
    c = FakeClient()
    ClaudeModel(model=MODEL, client=c).complete(REQ)
    p = c.params[0]
    assert p["system"] == REQ.system and p["messages"] == [{"role": "user", "content": REQ.user_message()}]
    assert p["output_config"] == {"effort": "low", "format": {"type": "json_schema", "schema": ANSWER_SCHEMA}}
    assert p["max_tokens"] == MIN_MAX_TOKENS and "temperature" not in p and "thinking" not in p
    assert p["metadata"] == {"user_id": safety_id("u-ie-home")} and "fallbacks" not in p


def test_parses_reply_and_counts_cached_input():
    r = ClaudeModel(model=MODEL, client=FakeClient(cached=100)).complete(REQ)
    assert r.data["state"] == "answered" and (r.input_tokens, r.cached_input_tokens, r.output_tokens) == (1000, 100, 120)
    assert r.notes == [] and not r.discounted
    assert cost_eur(MODEL, 1_000_000, 0, 1_000_000) == 12.0


@pytest.mark.parametrize("stop,note", [("refusal", "model_refusal"), ("max_tokens", "model_incomplete:max_tokens"),
                                       ("schema_enforcement_failed", "model_incomplete:schema_enforcement_failed")])
def test_other_stops_become_no_source_and_are_still_billed(stop, note):
    r = ClaudeModel(model=MODEL, client=FakeClient('{"state":"ans', stop=stop)).complete(REQ)
    assert r.data["state"] == "no_source" and r.notes == [note] and r.output_tokens == 120


@pytest.mark.parametrize("client", [FakeClient(exc=TimeoutError("slow")), FakeClient("not json"), FakeClient(None)])
def test_failures_raise_model_error(client):
    with pytest.raises(ModelError):
        ClaudeModel(model=MODEL, client=client).complete(REQ)


def test_record_then_replay(tmp_path):
    path = tmp_path / "rec.jsonl"
    first = RecordingModel(ClaudeModel(model=MODEL, client=FakeClient()), path).complete(REQ)
    assert ReplayModel(path, MODEL).complete(REQ).data == first.data
