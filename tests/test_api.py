import pytest
from fastapi.testclient import TestClient

from larkspur.api import create_app
from larkspur.assistant import Assistant
from larkspur.audit import verify
from larkspur.auth import TokenVerifier
from larkspur.breaker import SpendBreaker
from larkspur.corpus import load_templates

from conftest import AS_OF, AUDIENCE, ISSUER, USERS, cognito_payload, keycloak_payload


@pytest.fixture(params=["keycloak", "cognito"])
def client(request, jwks, store, model, audit, mint):
    payload = keycloak_payload if request.param == "keycloak" else cognito_payload
    verifier = TokenVerifier(provider=request.param, issuer=ISSUER, audience=AUDIENCE, jwks=jwks)
    assistant = Assistant(store=store, model=model, audit=audit,
                          breaker=SpendBreaker(run_cap_eur=1.0, user_daily_cap_eur=1.0))
    app = create_app(assistant=assistant, verifier=verifier, audit=audit, templates=load_templates(), as_of=AS_OF)
    c = TestClient(app)
    c.token = lambda sub: {"Authorization": f"Bearer {mint(payload(USERS[sub]))}"}
    c.assistant = assistant
    return c


def test_requires_token(client):
    assert client.get("/healthz").status_code == 200
    assert client.post("/v1/ask", json={"question": "storm?"}).status_code == 401
    assert client.post("/v1/ask", json={"question": "storm?"},
                       headers={"Authorization": "Bearer nope"}).status_code == 401


def test_me_matches_contract(client):
    r = client.get("/v1/me", headers=client.token("u-de-senior")).json()
    assert r["countries"] == ["DE"] and r["authority_eur"] == 50000 and r["clearance"] == 2


def test_ask_and_feedback(client, audit):
    r = client.post("/v1/ask", json={"question": "What is the storm definition?"}, headers=client.token("u-ie-home"))
    assert r.status_code == 200 and r.json()["state"] == "answered"
    rid = r.json()["request_id"]
    assert client.post("/v1/feedback", json={"request_id": rid, "rating": "up"},
                       headers=client.token("u-ie-home")).status_code == 200
    # someone else cannot rate (or probe) your answer
    assert client.post("/v1/feedback", json={"request_id": rid, "rating": "down"},
                       headers=client.token("u-de-home")).status_code == 404
    assert verify(audit.path) == (True, None)
    # free text in a rating is redacted like a question, before it is stored
    client.post("/v1/feedback", json={"request_id": rid, "rating": "down", "reason": "ask anna@example.com"},
                headers=client.token("u-ie-home"))
    assert "anna@example.com" not in audit.path.read_text() and "[EMAIL]" in audit.path.read_text()


def test_letters_role_check(client):
    body = {"template_id": "TPL-ACK-01",
            "fields": {"claim_ref": "HC-1", "date_received": "1 Dec 2026", "handler_name": "A"}}
    assert client.post("/v1/letters", json=body, headers=client.token("u-ie-home")).status_code == 200
    assert client.post("/v1/letters", json=body, headers=client.token("u-compliance")).status_code == 403
    body["fields"]["handler_name"] = "{x}"
    assert client.post("/v1/letters", json=body, headers=client.token("u-ie-home")).status_code == 422


def test_breaker_returns_429_and_is_audited(client, audit):
    client.assistant.breaker.record("u-ie-home", 5.0)
    r = client.post("/v1/ask", json={"question": "storm?"}, headers=client.token("u-ie-home"))
    assert r.status_code == 429
    assert '"type": "breaker"' in audit.path.read_text()
