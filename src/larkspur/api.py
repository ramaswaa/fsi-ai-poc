"""HTTP API. Every route except /healthz needs a verified bearer token; access decisions read Claims only."""

from __future__ import annotations

import json
import os
from collections import OrderedDict
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from . import guard, letters
from .answer import Answer
from .assistant import Assistant
from .audit import AuditLog
from .auth import AuthError, Claims, TokenVerifier
from .breaker import BreakerTripped
from .model import ModelError


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    attachment: str | None = Field(default=None, max_length=20000)


class FeedbackIn(BaseModel):
    request_id: str = Field(min_length=36, max_length=36)
    rating: Literal["up", "down"]
    reason: str | None = Field(default=None, max_length=500)


class LetterIn(BaseModel):
    template_id: str
    fields: dict[str, str]


_bearer = HTTPBearer(auto_error=False)


def create_app(*, assistant: Assistant, verifier: TokenVerifier, audit: AuditLog, templates: dict[str, dict],
               as_of: date | None = None) -> FastAPI:
    app = FastAPI(title="Larkspur claims assistant (fictional)", version="0.1.0")
    owners: OrderedDict[str, str] = OrderedDict()   # request_id -> sub, so feedback can only rate your own answers

    def claims_dep(cred: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> Claims:
        if cred is None:
            raise HTTPException(401, "missing bearer token")
        try:
            return verifier.verify(cred.credentials)
        except AuthError:
            raise HTTPException(401, "invalid token")

    @app.get("/healthz")
    def healthz():
        return {"ok": True}

    @app.get("/v1/me")
    def me(claims: Claims = Depends(claims_dep)):
        return claims.model_dump(mode="json")

    @app.post("/v1/ask", response_model=Answer)
    def ask(body: AskIn, claims: Claims = Depends(claims_dep)):
        try:
            ans = assistant.ask(claims, body.question, attachment=body.attachment, as_of=as_of)
        except BreakerTripped as e:
            audit.append("breaker", sub=claims.sub, scope=e.scope, spent_eur=round(e.spent, 6), cap_eur=e.cap)
            raise HTTPException(429, f"spend cap reached ({e.scope})")
        except ModelError:
            raise HTTPException(503, "model unavailable")
        owners[ans.request_id] = claims.sub
        while len(owners) > 50000:
            owners.popitem(last=False)
        return ans

    @app.post("/v1/feedback")
    def feedback(body: FeedbackIn, claims: Claims = Depends(claims_dep)):
        if owners.get(body.request_id) != claims.sub:
            raise HTTPException(404, "unknown request")
        audit.append("feedback", request_id=body.request_id, sub=claims.sub, rating=body.rating,
                     reason=guard.redact(body.reason)[0] if body.reason else None)
        return {"ok": True}

    @app.post("/v1/letters")
    def letter(body: LetterIn, claims: Claims = Depends(claims_dep)):
        if not claims.roles & {"handler", "senior_handler"}:
            raise HTTPException(403, "only claims handlers draft letters")
        tpl = templates.get(body.template_id)
        if tpl is None:
            raise HTTPException(404, "unknown template")
        try:
            out = letters.draft(tpl, body.fields)
        except letters.LetterError as e:
            raise HTTPException(422, str(e))
        audit.append("letter", sub=claims.sub, template_id=tpl["template_id"], fields=sorted(out["fields"]))
        return out

    return app


def app_from_env() -> FastAPI:
    """Build the app from LARKSPUR_* environment variables (used by uvicorn and the container)."""
    from .assistant import Settings
    from .breaker import SpendBreaker
    from .corpus import load_chunks, load_templates
    from .embed import HashEmbedder
    from .model import MockModel
    from .store import MemoryStore
    from . import tracing

    env = os.environ.get
    jwks = env("LARKSPUR_JWKS", "")
    jwks_src: str | dict = jwks if jwks.startswith("http") else json.loads(Path(jwks).read_text())
    verifier = TokenVerifier(provider=env("LARKSPUR_IDP", "keycloak"), issuer=env("LARKSPUR_ISSUER", ""),
                             audience=env("LARKSPUR_AUDIENCE", "larkspur-assistant"), jwks=jwks_src)
    audit = AuditLog(Path(env("LARKSPUR_AUDIT_PATH", "var/audit.jsonl")),
                     stdout=env("LARKSPUR_AUDIT_STDOUT") == "1")
    model_name = env("LARKSPUR_MODEL", "mock")
    if model_name == "mock":
        model = MockModel()
    else:
        from .openai_client import OpenAIModel
        model = OpenAIModel(model=model_name, effort=env("LARKSPUR_EFFORT", "low"))
    if env("LARKSPUR_EMBEDDER", "hash") == "openai":
        from .embed import CachedEmbedder
        from .openai_client import OpenAIEmbedder
        embedder = CachedEmbedder(OpenAIEmbedder(), Path(env("LARKSPUR_EMBED_CACHE", "var/embed_cache.json")))
    else:
        embedder = HashEmbedder()
    if env("LARKSPUR_STORE", "memory") == "pgvector":
        from .pgstore import PgVectorStore
        store = PgVectorStore(env("LARKSPUR_PG_DSN"), embedder)
    else:
        store = MemoryStore(embedder, load_chunks())
    assistant = Assistant(
        store=store, model=model, audit=audit,
        breaker=SpendBreaker(run_cap_eur=float(env("LARKSPUR_RUN_CAP_EUR", "2")),
                             user_daily_cap_eur=float(env("LARKSPUR_USER_CAP_EUR", "0.5"))),
        settings=Settings(min_score=float(env("LARKSPUR_MIN_SCORE", "0.12"))))
    as_of = env("LARKSPUR_AS_OF")
    app = create_app(assistant=assistant, verifier=verifier, audit=audit, templates=load_templates(),
                     as_of=date.fromisoformat(as_of) if as_of else None)
    tracing.setup(app)
    return app
