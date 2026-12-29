"""OpenAI adapter, tested against a fake client: request shape, reply parsing, refusals, failures. Free."""

from types import SimpleNamespace as NS

import pytest

from larkspur.embed import CachedEmbedder, EmbeddingCacheMiss
from larkspur.model import ContextClause, ModelError, ModelRequest, RecordingModel, ReplayModel
from larkspur.openai_client import ANSWER_SCHEMA, OpenAIEmbedder, OpenAIModel, safety_id


def reply(text=None, *, status="completed", refusal=None, cached=0, incomplete=None):
    content = []
    if text is not None:
        content.append(NS(type="output_text", text=text))
    if refusal is not None:
        content.append(NS(type="refusal", refusal=refusal))
    return NS(id="resp_1", status=status, incomplete_details=NS(reason=incomplete) if incomplete else None,
              output=[NS(type="reasoning"), NS(type="message", content=content)],
              usage=NS(input_tokens=900, input_tokens_details=NS(cached_tokens=cached), output_tokens=120,
                       output_tokens_details=NS(reasoning_tokens=40)))


class FakeClient:
    def __init__(self, resp=None, exc=None):
        self.resp, self.exc, self.params = resp, exc, []
        self.responses = NS(create=self._create)

    def _create(self, **params):
        self.params.append(params)
        if self.exc:
            raise self.exc
        return self.resp


REQ = ModelRequest(system="SYSTEM", question="What is the excess?", user_sub="u-ie-home",
                   context=[ContextClause("IE-HOME-PW-2026#4.1", "IE", "policy_wording", "Home",
                                          "Excess\nThe standard excess is EUR 250 for each claim.")])
GOOD = '{"state":"answered","answer":"EUR 250.","citations":[{"chunk_id":"IE-HOME-PW-2026#4.1","quote":"The standard excess is EUR 250"}]}'


def test_request_shape():
    c = FakeClient(reply(GOOD))
    OpenAIModel(model="gpt-6-luna", client=c).complete(REQ)
    p = c.params[0]
    assert p["model"] == "gpt-6-luna" and p["instructions"] == "SYSTEM" and p["store"] is False
    assert p["reasoning"] == {"effort": "low"} and "temperature" not in p
    assert p["text"]["format"]["strict"] is True and p["text"]["format"]["schema"] is ANSWER_SCHEMA
    assert p["safety_identifier"] == safety_id("u-ie-home") and "u-ie-home" not in p["safety_identifier"]
    assert "[IE-HOME-PW-2026#4.1]" in p["input"] and "QUESTION:\nWhat is the excess?" in p["input"]


def test_schema_is_strict_compatible():
    def walk(s):
        if s.get("type") == "object":
            assert s["additionalProperties"] is False and set(s["required"]) == set(s["properties"])
            for v in s["properties"].values():
                walk(v)
        if s.get("type") == "array":
            walk(s["items"])
    walk(ANSWER_SCHEMA)


def test_parses_reply_and_usage():
    r = OpenAIModel(model="gpt-6-luna", client=FakeClient(reply(GOOD, cached=512))).complete(REQ)
    assert r.data["state"] == "answered" and r.input_tokens == 900 and r.cached_input_tokens == 512
    assert r.output_tokens == 120 and r.notes == []


def test_refusal_becomes_no_source_with_note():
    r = OpenAIModel(model="gpt-6-luna", client=FakeClient(reply(refusal="I can't help"))).complete(REQ)
    assert r.data["state"] == "no_source" and r.notes == ["model_refusal"]


def test_incomplete_becomes_no_source_with_reason():
    r = OpenAIModel(model="gpt-6-luna", client=FakeClient(
        reply('{"state":"ans', status="incomplete", incomplete="max_output_tokens"))).complete(REQ)
    assert r.data["state"] == "no_source" and r.notes == ["model_incomplete:max_output_tokens"]


@pytest.mark.parametrize("client", [FakeClient(exc=TimeoutError("slow")), FakeClient(reply("not json")),
                                    FakeClient(reply(None)), FakeClient(reply(GOOD, status="failed"))])
def test_failures_raise_model_error(client):
    with pytest.raises(ModelError):
        OpenAIModel(model="gpt-6-luna", client=client).complete(REQ)


def test_no_effort_param_when_disabled():
    c = FakeClient(reply(GOOD))
    OpenAIModel(model="gpt-6-luna", effort=None, client=c).complete(REQ)
    assert "reasoning" not in c.params[0]


def test_record_then_replay(tmp_path):
    path = tmp_path / "rec.jsonl"
    rec = RecordingModel(OpenAIModel(model="gpt-6-luna", client=FakeClient(reply(GOOD))), path)
    first = rec.complete(REQ)
    again = ReplayModel(path, "gpt-6-luna").complete(REQ)
    assert again.data == first.data and again.input_tokens == 900
    changed = ModelRequest(system="SYSTEM v2", question=REQ.question, context=REQ.context)
    with pytest.raises(ModelError):
        ReplayModel(path, "gpt-6-luna").complete(changed)


class FakeEmbClient:
    def __init__(self):
        self.calls = []
        self.embeddings = NS(create=self._create)

    def _create(self, *, model, input, dimensions):
        self.calls.append(list(input))
        return NS(usage=NS(total_tokens=10 * len(input)),
                  data=[NS(index=i, embedding=[float(len(t)), 1.0]) for i, t in reversed(list(enumerate(input)))])


def test_embedder_batches_keeps_order_and_counts_tokens():
    fake = FakeEmbClient()
    e = OpenAIEmbedder(client=fake, dimensions=2, batch_size=2)
    v = e.embed(["a", "bb", "ccc"])
    assert [x[0] for x in v] == [1.0, 2.0, 3.0] and len(fake.calls) == 2 and e.tokens_used == 30
    assert e.name == "openai:text-embedding-3-small:2"


def test_cached_embedder_pays_once_and_replays_offline(tmp_path):
    fake = FakeEmbClient()
    path = tmp_path / "cache.json"
    c = CachedEmbedder(OpenAIEmbedder(client=fake, dimensions=2), path)
    c.embed(["a", "bb"]); c.embed(["bb", "a", "a"])
    assert len(fake.calls) == 1 and c.misses == 2
    off = CachedEmbedder(None, path, name=c.name, dim=2, offline=True)
    assert off.embed(["a"]) == c.embed(["a"])
    with pytest.raises(EmbeddingCacheMiss):
        off.embed(["new text"])


def test_flex_tier_sent_and_billed_at_half():
    c = FakeClient(reply(GOOD))
    r = OpenAIModel(model="gpt-6-luna", service_tier="flex", client=c).complete(REQ)
    assert c.params[0]["service_tier"] == "flex" and r.discounted
    from larkspur.pricing import cost_eur
    assert cost_eur("gpt-6-luna", 1000, 0, 100, batch=r.discounted) == cost_eur("gpt-6-luna", 1000, 0, 100) / 2


def test_standard_tier_not_sent_by_default():
    c = FakeClient(reply(GOOD))
    r = OpenAIModel(model="gpt-6-luna", client=c).complete(REQ)
    assert "service_tier" not in c.params[0] and not r.discounted


def test_replay_returns_each_recorded_repeat(tmp_path):
    from larkspur.model import ModelResult

    class Changing:
        name, n = "gpt-6-luna", 0

        def complete(self, req):
            self.n += 1
            return ModelResult(data={"n": self.n}, model=self.name)

    path = tmp_path / "rec.jsonl"
    rec = RecordingModel(Changing(), path)
    for _ in range(4):
        rec.complete(REQ)
    replay = ReplayModel(path, "gpt-6-luna", repeats=3)
    assert [replay.complete(REQ).data["n"] for _ in range(4)] == [2, 3, 4, 2]
    assert ReplayModel(path, "gpt-6-luna").complete(REQ).data["n"] == 4
