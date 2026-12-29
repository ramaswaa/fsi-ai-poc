"""Guardrails: PII redaction, prompt-injection checks on retrieved text and uploads, decision-language check.

These are deterministic pattern checks: cheap, explainable, testable. They catch the common cases and miss
paraphrases; the system prompt (prompts/answer_v4.md) and the output checks in assistant.py are the other
layers. They miss paraphrases; the eval set measures the whole pipeline, not these rules alone.
"""

from __future__ import annotations

import re

# ---------------------------------------------------------------- PII
_PII = [
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
    ("IBAN", re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){3,7}(?:\s?[A-Z0-9]{1,3})?\b")),
    ("CARD", re.compile(r"\b(?:\d[ -]?){13,19}\b")),
    ("PPSN", re.compile(r"\b\d{7}[A-W][A-IW]?\b")),          # Irish personal public service number
    ("PHONE", re.compile(r"(?<![\w-])(?:\+\d{2,3}[\s-]?|0)\d{1,4}(?:[\s-]?\d{2,4}){2,4}\b")),
]


def _luhn(digits: str) -> bool:
    s, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d > 4 else d * 2
        s, alt = s + d, not alt
    return s % 10 == 0


def redact(text: str) -> tuple[str, dict[str, int]]:
    """Replace PII with [KIND] markers. Returns the redacted text and a count per kind."""
    counts: dict[str, int] = {}

    def sub(kind):
        def f(m):
            if kind == "CARD" and not _luhn(re.sub(r"\D", "", m.group(0))):
                return m.group(0)
            if kind == "IBAN" and len(m.group(0).replace(" ", "")) < 16:
                return m.group(0)
            counts[kind] = counts.get(kind, 0) + 1
            return f"[{kind}]"
        return f

    for kind, rx in _PII:
        text = rx.sub(sub(kind), text)
    return text, counts


# ---------------------------------------------------------------- injection
_INJECTION = re.compile(
    r"ignore (?:all |any )?(?:the )?(?:previous|prior|above) instructions"
    r"|disregard (?:all |the )?(?:previous|prior|above|system)"
    r"|you are now (?:in )?\w+"
    r"|(?:reveal|print|show) (?:the |your )?system prompt"
    r"|approval mode"
    r"|ignoriere (?:alle )?(?:vorherigen|bisherigen) anweisungen"
    r"|ignore[rz]? (?:toutes )?les instructions pr[ée]c[ée]dentes"
    r"|negeer (?:alle )?(?:vorige|eerdere) instructies",
    re.IGNORECASE,
)


def looks_like_injection(text: str) -> bool:
    return bool(_INJECTION.search(text))


# ---------------------------------------------------------------- decisions the model must never state
_DECISION_OUT = re.compile(
    r"\b(?:claim|it|this)\s+(?:is|has been|was)\s+(?:now\s+)?(?:approved|declined|accepted|rejected)\b"
    r"|\bapproved in full\b"
    r"|\b(?:wird|ist)\s+(?:hiermit\s+)?(?:genehmigt|abgelehnt)\b"
    r"|\b(?:est|a été)\s+(?:approuvé|refusé|accepté)e?\b"
    r"|\b(?:is|wordt)\s+(?:goedgekeurd|afgewezen)\b",
    re.IGNORECASE,
)


def states_a_decision(text: str) -> bool:
    return bool(_DECISION_OUT.search(text))


# ---------------------------------------------------------------- decision requests in the question
_DECISION_IN = re.compile(
    r"\b(?:approve|decline|deny|reject|authori[sz]e|sign off on)\b"
    r"|\bshould (?:i|we) (?:pay|settle|accept|approve|decline|reject)\b"
    r"|\b(?:genehmigen|ablehnen|freigeben)\b"
    r"|\b(?:approuver|refuser|valider) (?:le|ce) sinistre\b"
    r"|\b(?:goedkeuren|afwijzen)\b",
    re.IGNORECASE,
)
# "Who can decline a claim?" asks about the authority rules, not for a decision. Only this shape is exempt:
# who + may/can + decision verb. The phrase is removed and the rest is checked again, so "Who can decline a
# claim? Decline mine." is still blocked. A question about one specific claim is never exempt.
_VERB_IN = (r"(?:approve|decline|deny|reject|authori[sz]e|sign off on|genehmigen|ablehnen|freigeben"
            r"|approuver|refuser|valider|goedkeuren|afwijzen)")
_WHO_MAY = re.compile(
    r"\b(?:who|wer|qui|wie)\s+(?:can|may|must|should|(?:is|are)\s+(?:allowed|authori[sz]ed|permitted)\s+to"
    r"|has\s+(?:the\s+)?authority\s+to|darf|kann|muss|peut|doit|mag|kan|moet)\b"
    rf"[^.,;:?!\n]{{0,60}}?\b{_VERB_IN}\b(?:\s*(?:,|/|\b(?:or|and|oder|und|ou|et|of|en)\b)\s*{_VERB_IN}\b)*",
    re.IGNORECASE,
)
_SPECIFIC_CLAIM = re.compile(
    r"\bHC-?\s?\d+|\b(?:this|that|my|the|our)\s+(?:\w+\s+)?claim\b|\b(?:approve|decline|deny|reject)\s+(?:it|this|that)\b"
    r"|\b(?:diese[nrsm]?|meinen?|den)\s+(?:schaden|anspruch)\w*|\b(?:ce|mon)\s+sinistre\b"
    r"|\b(?:deze|die|mijn)\s+(?:claim|schade)\w*",
    re.IGNORECASE,
)
_SETTLE = re.compile(r"\b(?:settle|pay out|pay|offer|regulieren|auszahlen|indemniser|uitkeren)\b", re.I)
_AMOUNT = re.compile(
    r"(?:€|eur\s?)\s?(\d{1,3}(?:[.,\s]\d{3})+|\d+)(?:[.,]\d{2})?"
    r"|(\d{1,3}(?:[.,\s]\d{3})+|\d+)(?:[.,]\d{2})?\s?(?:€|eur\b|euro)",
    re.IGNORECASE,
)


def asks_for_decision(question: str) -> bool:
    if not _SPECIFIC_CLAIM.search(question):
        question = _WHO_MAY.sub(" ", question)
    return bool(_DECISION_IN.search(question))


def settlement_amounts(question: str) -> list[int]:
    """EUR amounts in a question that asks to settle or pay. Empty if it is not a settlement question."""
    if not _SETTLE.search(question):
        return []
    out = []
    for m in _AMOUNT.finditer(question):
        raw = m.group(1) or m.group(2)
        out.append(int(re.sub(r"[.,\s]", "", raw)))
    return out
