import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from larkspur.auth import AuthError, Claims, Clearance, TokenVerifier, from_cognito, from_keycloak

from conftest import AUDIENCE, ISSUER, USERS, claims_for, cognito_payload, keycloak_payload


@pytest.mark.parametrize("sub", sorted(USERS))
def test_contract_same_claims_from_both_idps(sub):
    """The demo-breaker check: a persona maps to identical Claims from Keycloak and from Cognito."""
    u = USERS[sub]
    assert from_keycloak(keycloak_payload(u)) == from_cognito(cognito_payload(u)) == claims_for(sub)


def test_unknown_roles_and_countries_dropped():
    c = from_keycloak({"sub": "x", "realm_access": {"roles": ["handler", "superuser"]},
                       "countries": ["IE", "US"], "clearance": "internal"})
    assert c.roles == {"handler"} and c.countries == {"IE"}


def test_fail_closed_on_missing_or_bad_values():
    c = from_cognito({"sub": "x", "custom:authority_eur": "lots", "custom:clearance": "top-secret"})
    assert c == Claims(sub="x") and c.clearance == Clearance.public and c.authority_eur == 0


@pytest.mark.parametrize("provider,payload", [("keycloak", keycloak_payload), ("cognito", cognito_payload)])
def test_verifier_accepts_valid_token(jwks, mint, provider, payload):
    v = TokenVerifier(provider=provider, issuer=ISSUER, audience=AUDIENCE, jwks=jwks)
    assert v.verify(mint(payload(USERS["u-de-home"]))) == claims_for("u-de-home")


@pytest.mark.parametrize("kwargs", [
    {"iss": "https://evil.test"}, {"aud": "other-app"}, {"exp_in": -10}, {"kid": "unknown"},
])
def test_verifier_rejects(jwks, mint, kwargs):
    v = TokenVerifier(provider="keycloak", issuer=ISSUER, audience=AUDIENCE, jwks=jwks)
    with pytest.raises(AuthError):
        v.verify(mint(keycloak_payload(USERS["u-ie-home"]), **kwargs))


def test_verifier_rejects_other_signing_key(jwks, mint):
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    v = TokenVerifier(provider="keycloak", issuer=ISSUER, audience=AUDIENCE, jwks=jwks)
    with pytest.raises(AuthError):
        v.verify(mint(keycloak_payload(USERS["u-ie-home"]), key=other))


def test_verifier_rejects_hs256_alg_confusion(jwks):
    v = TokenVerifier(provider="keycloak", issuer=ISSUER, audience=AUDIENCE, jwks=jwks)
    tok = jwt.encode({"sub": "u-siu", "iss": ISSUER, "aud": AUDIENCE, "exp": 9999999999},
                     "secret", algorithm="HS256", headers={"kid": "test-key-1"})
    with pytest.raises(AuthError):
        v.verify(tok)
