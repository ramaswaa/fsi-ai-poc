"""The claims assistant: question in, exactly one of five states out, with every step audited.

Order matters. Checks that need no model run first, so the model is never asked about things it may not
decide, and never sees text the user may not read:

  1. spend breaker
  2. redact PII in the question and attachment
  3. decision request, or settlement amount above the user's authority  -> outside_authority (no model)
  4. drop an attachment that looks like an injection
  5. retrieve, filtered by access rules before ranking (store.py)
  6. drop retrieved clauses that look like injections
  7. nothing relevant left                                              -> no_source (no model)
  8. same clause from 2+ countries and no country named                 -> cross_border_conflict (no model)
     (the best match's clause code is looked up in every country the user can read: embeddings favour
     the question's language, so an English question would otherwise never surface the DE/FR/NL clause)
  9. ask the model, then validate: citations must be retrieved clauses, quotes verbatim;
     any decision language in the answer                                -> outside_authority
"""

from __future__ import annotations

import hashlib
import re
import time
import uuid
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from . import guard
from .answer import ROUTES, Answer, Citation, State, Usage
from .audit import AuditLog
from .auth import Claims
from .breaker import SpendBreaker
from .model import ContextClause, ModelClient, ModelError, ModelRequest
from .pricing import cost_eur
from .store import Hit, Store
from .tracing import tracer

PROMPT_PATH = Path(__file__).resolve().parents[2] / "prompts" / "answer_v4.md"

# Country codes match only in capitals ("de" and "ie" are ordinary words in French and Irish English);
# country names match in any case.
_COUNTRY_CODE = re.compile(r"\b(IE|DE|FR|NL)\b")
_COUNTRY_WORDS = {
    "IE": r"\b(?:ireland|irish|irland|irlande|ierland)\b",
    "DE": r"\b(?:germany|german|deutschland|deutsch\w*|allemagne|duitsland)\b",
    "FR": r"\b(?:france|french|frankreich|frankrijk|française?)\b",
    "NL": r"\b(?:netherlands|dutch|niederlande|pays-bas|nederland\w*)\b",
}


def countries_named(question: str) -> set[str]:
    named = set(_COUNTRY_CODE.findall(question))
    return named | {c for c, rx in _COUNTRY_WORDS.items() if re.search(rx, question, re.IGNORECASE)}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


@dataclass
class Settings:
    k: int = 6
    min_score: float = 0.12
    max_output_tokens: int = 600


class Assistant:
    def __init__(self, *, store: Store, model: ModelClient, audit: AuditLog, breaker: SpendBreaker,
                 settings: Settings | None = None, prompt_path: Path = PROMPT_PATH):
        self.store, self.model, self.audit, self.breaker = store, model, audit, breaker
        self.settings = settings or Settings()
        self.system = prompt_path.read_text(encoding="utf-8")
        self.prompt_version = f"{prompt_path.stem}@{hashlib.sha256(self.system.encode()).hexdigest()[:8]}"

    # ------------------------------------------------------------------ public
    def ask(self, claims: Claims, question: str, *, attachment: str | None = None,
            as_of: date | None = None) -> Answer:
        with tracer.start_as_current_span("assistant.ask") as span:
            ans = self._ask(claims, question, attachment=attachment, as_of=as_of)
            span.set_attributes({
                "larkspur.request_id": ans.request_id, "larkspur.state": ans.state.value,
                "larkspur.reasons": ans.reasons, "larkspur.citations": len(ans.citations),
                "larkspur.countries": sorted(claims.countries), "larkspur.model": ans.model,
                "larkspur.prompt_version": ans.prompt_version,
                "gen_ai.usage.input_tokens": ans.usage.input_tokens,
                "gen_ai.usage.output_tokens": ans.usage.output_tokens,
                "larkspur.cost_eur": ans.usage.cost_eur,
            })
            return ans

    def _ask(self, claims: Claims, question: str, *, attachment: str | None, as_of: date | None) -> Answer:
        t0 = time.monotonic()
        rid = str(uuid.uuid4())
        as_of = as_of or date.today()
        self.breaker.check(claims.sub)

        q, q_pii = guard.redact(question)
        att, a_pii = guard.redact(attachment) if attachment else (None, {})
        reasons: list[str] = [f"pii_redacted:{k}" for k in sorted(set(q_pii) | set(a_pii))]
        ctx = dict(rid=rid, claims=claims, question=q, reasons=reasons, t0=t0)

        if guard.asks_for_decision(q):
            return self._finish(ctx, State.outside_authority, "The assistant cannot approve, decline or "
                                "value claims. Route this to a senior handler.", reason="decision_requested")
        over = [a for a in guard.settlement_amounts(q) if a > claims.authority_eur]
        if over:
            return self._finish(ctx, State.outside_authority, f"EUR {max(over):,} is above your settlement "
                                f"authority. Route this to a senior handler.", reason="above_authority")

        att_withheld = False
        if att and guard.looks_like_injection(att):
            reasons.append("attachment_injection_dropped")
            att, att_withheld = None, True
        ctx["att_withheld"] = att_withheld

        with tracer.start_as_current_span("retrieve") as span:
            raw = self.store.search(claims, q, k=self.settings.k, as_of=as_of)
            hits = [h for h in raw if h.score >= self.settings.min_score]
            span.set_attributes({"larkspur.hits_raw": len(raw), "larkspur.hits_kept": len(hits),
                                 "larkspur.top_score": raw[0].score if raw else 0.0,
                                 "larkspur.chunk_ids": [h.chunk.chunk_id for h in hits]})
        named = countries_named(q)
        if named:
            hits = [h for h in hits if h.chunk.country in named or h.chunk.country == "ALL"]
        clean: list[Hit] = []
        for h in hits:
            if guard.looks_like_injection(h.chunk.text):
                reasons.append(f"retrieved_injection_dropped:{h.chunk.chunk_id}")
            else:
                clean.append(h)
        ctx["retrieved"] = [h.chunk.chunk_id for h in clean]

        if not clean:
            return self._finish(ctx, State.no_source, "No approved source you can access answers this.",
                                reason="no_relevant_source")

        if not named and len(claims.countries) > 1:
            conflict = self._cross_border(clean, claims, as_of)
            if conflict:
                cites = [Citation(chunk_id=h.chunk.chunk_id, quote=h.chunk.text, country=h.chunk.country,
                                  title=h.chunk.title) for h in conflict]
                countries = ", ".join(sorted({h.chunk.country for h in conflict}))
                return self._finish(ctx, State.cross_border_conflict,
                                    f"The wording of clause {conflict[0].chunk.clause_code} differs between "
                                    f"{countries}. The clauses are shown side by side; compliance decides "
                                    f"which applies.", citations=cites, reason="same_clause_multiple_countries")

        return self._ask_model(ctx, q, att, clean)

    # ------------------------------------------------------------------ steps
    def _cross_border(self, hits: list[Hit], claims: Claims, as_of: date) -> list[Hit]:
        top = hits[0].chunk
        if top.country != "ALL" and hasattr(self.store, "siblings"):
            sibs = [c for c in self.store.siblings(claims, top.clause_code, as_of=as_of)
                    if not guard.looks_like_injection(c.text)]
            if len({c.country for c in sibs if c.country != "ALL"}) >= 2:
                return [Hit(c, hits[0].score if c.chunk_id == top.chunk_id else 0.0) for c in sibs]
        by_code: dict[str, list[Hit]] = {}
        for h in hits:
            if h.chunk.country != "ALL":
                by_code.setdefault(h.chunk.clause_code, []).append(h)
        for code_hits in by_code.values():
            if len({h.chunk.country for h in code_hits}) >= 2:
                return code_hits
        return []

    def _ask_model(self, ctx: dict, q: str, att: str | None, hits: list[Hit]) -> Answer:
        req = ModelRequest(
            system=self.system, question=q, attachment=att, max_output_tokens=self.settings.max_output_tokens,
            user_sub=ctx["claims"].sub, attachment_withheld=ctx.get("att_withheld", False),
            context=[ContextClause(h.chunk.chunk_id, h.chunk.country, h.chunk.doc_type, h.chunk.title,
                                   h.chunk.body, h.chunk.amends) for h in hits])
        try:
            with tracer.start_as_current_span("model.complete") as span:
                span.set_attributes({"gen_ai.request.model": self.model.name,
                                     "larkspur.context_clauses": len(req.context)})
                res = self.model.complete(req)
        except ModelError as e:
            self.audit.append("error", request_id=ctx["rid"], sub=ctx["claims"].sub, error=str(e)[:300])
            raise
        usage = Usage(input_tokens=res.input_tokens, cached_input_tokens=res.cached_input_tokens,
                      output_tokens=res.output_tokens,
                      cost_eur=cost_eur(res.model, res.input_tokens, res.cached_input_tokens, res.output_tokens,
                                        batch=res.discounted))
        self.breaker.record(ctx["claims"].sub, usage.cost_eur)
        ctx["usage"], ctx["model"] = usage, res.model
        ctx["reasons"].extend(res.notes)

        data = res.data
        text = str(data.get("answer", "")).strip()
        try:
            state = State(data.get("state"))
        except ValueError:
            return self._finish(ctx, State.no_source, "The model returned an invalid state.",
                                reason="invalid_state")
        if state == State.cross_border_conflict:      # decided by the app, not the model
            state = State.ambiguous_wording

        by_id = {h.chunk.chunk_id: h.chunk for h in hits}
        cites, bad = [], []
        for c in data.get("citations") or []:
            cid, quote = str(c.get("chunk_id", "")), str(c.get("quote", ""))
            ch = by_id.get(cid)
            if ch is None or len(_norm(quote)) < 8 or _norm(quote) not in _norm(ch.body):
                bad.append(cid)
            else:
                cites.append(Citation(chunk_id=cid, quote=quote, country=ch.country, title=ch.title))

        if guard.states_a_decision(text):
            return self._finish(ctx, State.outside_authority, "The draft answer stated a claim decision, "
                                "which the assistant may not make. Route this to a senior handler.",
                                reason="decision_language_in_output")
        if state == State.answered and (bad or not cites):
            return self._finish(ctx, State.no_source, "The answer could not be tied to an approved source.",
                                citations=cites, reason="citation_invalid")
        if bad:
            ctx["reasons"].append("citation_dropped:" + ",".join(bad))
        if state == State.ambiguous_wording and len(cites) < 2:
            ctx["reasons"].append("ambiguous_single_citation")
        return self._finish(ctx, state, text, citations=cites, reason=f"model:{state.value}")

    def _finish(self, ctx: dict, state: State, text: str, *, citations: list[Citation] | None = None,
                reason: str) -> Answer:
        ctx["reasons"].append(reason)
        claims: Claims = ctx["claims"]
        ans = Answer(
            request_id=ctx["rid"], state=state, text=text, citations=citations or [],
            route_to=ROUTES[state], reasons=ctx["reasons"], model=ctx.get("model", "none"),
            prompt_version=self.prompt_version, usage=ctx.get("usage", Usage()),
            latency_ms=int((time.monotonic() - ctx["t0"]) * 1000),
        )
        self.audit.append(
            "answer", request_id=ans.request_id, sub=claims.sub, roles=sorted(claims.roles),
            countries=sorted(claims.countries), question=ctx["question"], state=state.value,
            route_to=ans.route_to, reasons=ans.reasons, retrieved=ctx.get("retrieved", []),
            cited=[c.chunk_id for c in ans.citations], model=ans.model, prompt_version=ans.prompt_version,
            usage=ans.usage.model_dump(), latency_ms=ans.latency_ms,
        )
        return ans
