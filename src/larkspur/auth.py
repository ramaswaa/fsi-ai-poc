"""Identity: one normalized claim contract, mapped from Keycloak (local) and Cognito (AWS) tokens.

Every access decision in the app reads `Claims`, never a raw token. Both identity providers are mapped to
it here, and tests/test_auth.py checks that the same persona gives the same `Claims` from either provider,
so role-mapping drift between local and cloud fails CI instead of breaking a demo.

Fail closed: a missing or unknown value gives the least access (no roles, no countries, public clearance).
"""

from __future__ import annotations

from enum import IntEnum
from typing import Any

import jwt
from pydantic import BaseModel, Field

COUNTRIES = {"IE", "DE", "FR", "NL"}


class Clearance(IntEnum):
    public = 0
    internal = 1
    confidential = 2
    restricted = 3

    @classmethod
    def parse(cls, value: Any) -> "Clearance":
        try:
            return cls[str(value).strip().lower()]
        except KeyError:
            return cls.public


ROLES = {"handler", "senior_handler", "compliance", "admin"}


class Claims(BaseModel, frozen=True):
    sub: str
    roles: frozenset[str] = Field(default_factory=frozenset)
    countries: frozenset[str] = Field(default_factory=frozenset)
    teams: frozenset[str] = Field(default_factory=frozenset)
    authority_eur: int = 0
    clearance: Clearance = Clearance.public

    @classmethod
    def build(cls, *, sub, roles=(), countries=(), teams=(), authority_eur=0, clearance="public") -> "Claims":
        return cls(
            sub=str(sub),
            roles=frozenset(r for r in (str(x).strip().lower() for x in roles) if r in ROLES),
            countries=frozenset(c for c in (str(x).strip().upper() for x in countries) if c in COUNTRIES),
            teams=frozenset(t for t in (str(x).strip().lower() for x in teams) if t),
            authority_eur=_int(authority_eur),
            clearance=Clearance.parse(clearance),
        )


def _int(v: Any) -> int:
    try:
        return max(0, int(str(v).strip()))
    except (TypeError, ValueError):
        return 0


def _list(v: Any) -> list[str]:
    """Keycloak sends JSON lists; Cognito custom attributes are strings, so we use comma-separated values."""
    if v is None:
        return []
    if isinstance(v, str):
        return [x for x in (p.strip() for p in v.split(",")) if x]
    if isinstance(v, (list, tuple, set, frozenset)):
        return [str(x) for x in v]
    return []


def from_keycloak(token: dict[str, Any]) -> Claims:
    """Keycloak: realm roles in realm_access.roles; attributes added by protocol mappers as top-level claims."""
    return Claims.build(
        sub=token["sub"],
        roles=_list((token.get("realm_access") or {}).get("roles")),
        countries=_list(token.get("countries")),
        teams=_list(token.get("teams")),
        authority_eur=token.get("authority_eur", 0),
        clearance=token.get("clearance", "public"),
    )


def from_cognito(token: dict[str, Any]) -> Claims:
    """Cognito ID token: groups in cognito:groups; custom attributes as custom:* strings.

    Access tokens do not carry custom attributes unless a pre-token-generation trigger adds them, so the app
    is configured to accept the ID token (see infra/aws/README.md).
    """
    return Claims.build(
        sub=token["sub"],
        roles=_list(token.get("cognito:groups")),
        countries=_list(token.get("custom:countries")),
        teams=_list(token.get("custom:teams")),
        authority_eur=token.get("custom:authority_eur", 0),
        clearance=token.get("custom:clearance", "public"),
    )


NORMALIZERS = {"keycloak": from_keycloak, "cognito": from_cognito}


class AuthError(Exception):
    pass


class TokenVerifier:
    """Verifies a JWT (signature, issuer, audience, expiry) and maps it to Claims.

    `jwks` is either a JWKS URL (production) or a dict JWK set (local dev and tests).
    """

    def __init__(self, *, provider: str, issuer: str, audience: str, jwks: str | dict):
        if provider not in NORMALIZERS:
            raise ValueError(f"unknown identity provider {provider!r}")
        self.provider, self.issuer, self.audience = provider, issuer, audience
        if isinstance(jwks, str):
            self._client = jwt.PyJWKClient(jwks, cache_keys=True)
            self._keys = None
        else:
            self._client = None
            self._keys = {k["kid"]: jwt.PyJWK(k) for k in jwks["keys"]}

    def _key(self, token: str):
        if self._client is not None:
            return self._client.get_signing_key_from_jwt(token).key
        kid = jwt.get_unverified_header(token).get("kid")
        if kid not in self._keys:
            raise AuthError("unknown signing key")
        return self._keys[kid].key

    def verify(self, token: str) -> Claims:
        try:
            payload = jwt.decode(
                token, self._key(token), algorithms=["RS256"], audience=self.audience, issuer=self.issuer,
                options={"require": ["exp", "iss", "sub"]},
            )
        except (jwt.PyJWTError, AuthError) as e:
            raise AuthError(str(e)) from e
        return NORMALIZERS[self.provider](payload)
