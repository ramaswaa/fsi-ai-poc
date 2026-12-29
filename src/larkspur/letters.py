"""Letters are filled from approved templates only, and returned with a diff against the template.

The model (later) may propose field values; it never writes letter text. The rendered letter is checked
to match the template exactly outside the fields.
"""

from __future__ import annotations

import difflib
import re

from .guard import looks_like_injection

MAX_FIELD = 500


class LetterError(ValueError):
    pass


def _pattern(body: str, fields: list[str]) -> re.Pattern:
    parts = re.split(r"(\{\w+\})", body)
    rx = "".join(r"(.+?)" if p[1:-1] in fields and p.startswith("{") else re.escape(p) for p in parts)
    return re.compile(rx, re.S)


def draft(template: dict, values: dict[str, str]) -> dict:
    fields = template["fields"]
    missing = [f for f in fields if not str(values.get(f, "")).strip()]
    extra = sorted(set(values) - set(fields))
    if missing or extra:
        raise LetterError(f"missing fields {missing}, unknown fields {extra}")
    clean = {}
    for f in fields:
        v = str(values[f]).strip()
        if len(v) > MAX_FIELD or "{" in v or "}" in v:
            raise LetterError(f"field {f!r} is too long or contains braces")
        if looks_like_injection(v):
            raise LetterError(f"field {f!r} contains instruction-like text")
        clean[f] = v
    letter = template["body"].format_map(clean)
    if not _pattern(template["body"], fields).fullmatch(letter):
        raise LetterError("rendered letter does not match the approved template")
    diff = "".join(difflib.unified_diff(
        template["body"].splitlines(keepends=True), letter.splitlines(keepends=True),
        fromfile=f"{template['template_id']} (approved)", tofile="draft"))
    return {"template_id": template["template_id"], "letter": letter, "fields": clean, "diff": diff}
