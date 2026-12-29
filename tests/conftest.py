from __future__ import annotations

import time
from datetime import date

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from larkspur.assistant import Assistant
from larkspur.audit import AuditLog
from larkspur.auth import Claims
from larkspur.breaker import SpendBreaker
from larkspur.corpus import load_chunks, load_users
from larkspur.embed import HashEmbedder
from larkspur.model import MockModel
from larkspur.store import MemoryStore

AS_OF = date(2026, 12, 21)
ISSUER, AUDIENCE, KID = "https://idp.test/realms/larkspur", "larkspur-assistant", "test-key-1"

USERS = {u["sub"]: u for u in load_users()}


def claims_for(sub: str) -> Claims:
    u = USERS[sub]
    return Claims.build(sub=u["sub"], roles=u["roles"], countries=u["countries"], teams=u["teams"],
                        authority_eur=u["authority_eur"], clearance=u["clearance"])


def keycloak_payload(u: dict) -> dict:
    return {"sub": u["sub"], "realm_access": {"roles": u["roles"] + ["offline_access", "uma_authorization"]},
            "countries": u["countries"], "teams": u["teams"], "authority_eur": u["authority_eur"],
            "clearance": u["clearance"]}


def cognito_payload(u: dict) -> dict:
    return {"sub": u["sub"], "token_use": "id", "cognito:groups": u["roles"],
            "custom:countries": ",".join(u["countries"]), "custom:teams": ",".join(u["teams"]),
            "custom:authority_eur": str(u["authority_eur"]), "custom:clearance": u["clearance"]}


@pytest.fixture(scope="session")
def rsa_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(scope="session")
def jwks(rsa_key):
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(rsa_key.public_key(), as_dict=True)
    jwk.update(kid=KID, alg="RS256", use="sig")
    return {"keys": [jwk]}


@pytest.fixture(scope="session")
def mint(rsa_key):
    def _mint(payload: dict, *, iss=ISSUER, aud=AUDIENCE, exp_in=300, kid=KID, key=None) -> str:
        body = {**payload, "iss": iss, "aud": aud, "iat": int(time.time()), "exp": int(time.time()) + exp_in}
        return jwt.encode(body, key or rsa_key, algorithm="RS256", headers={"kid": kid})
    return _mint


@pytest.fixture(scope="session")
def chunks():
    return load_chunks()


@pytest.fixture
def store(chunks):
    return MemoryStore(HashEmbedder(), chunks)


@pytest.fixture
def audit(tmp_path):
    return AuditLog(tmp_path / "audit.jsonl")


@pytest.fixture
def model():
    return MockModel()


@pytest.fixture
def assistant(store, model, audit):
    return Assistant(store=store, model=model, audit=audit,
                     breaker=SpendBreaker(run_cap_eur=1.0, user_daily_cap_eur=1.0))
