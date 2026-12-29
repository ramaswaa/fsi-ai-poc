"""Access control: the single rule that decides whether a user may read a chunk.

Applied *before* ranking (store.py), and expressed again as SQL for pgvector so both stores
enforce the same rule; tests/test_leaks.py checks every persona against every chunk.

A user may read a chunk only if all of these hold:
  1. the user has a reading role (handler, senior_handler, compliance); admin alone reads nothing;
  2. the chunk's country is one of the user's countries, or the chunk is group-wide (ALL) and the user
     has at least one country;
  3. the chunk has no team restriction, or shares a team with the user;
  4. the chunk's classification is at or below the user's clearance;
  5. the document is in force on the as-of date (expired and not-yet-effective documents are excluded).
"""

from __future__ import annotations

from datetime import date

from .auth import Claims, Clearance
from .corpus import Chunk

READING_ROLES = frozenset({"handler", "senior_handler", "compliance"})


def in_force(chunk: Chunk, as_of: date) -> bool:
    if date.fromisoformat(chunk.effective_from) > as_of:
        return False
    return chunk.effective_to is None or date.fromisoformat(chunk.effective_to) >= as_of


def can_read(claims: Claims, chunk: Chunk, as_of: date) -> bool:
    if not (claims.roles & READING_ROLES):
        return False
    if chunk.country == "ALL":
        if not claims.countries:
            return False
    elif chunk.country not in claims.countries:
        return False
    if chunk.teams and not (set(chunk.teams) & claims.teams):
        return False
    if Clearance.parse(chunk.classification) > claims.clearance:
        return False
    return in_force(chunk, as_of)


def sql_filter(claims: Claims, as_of: date) -> tuple[str, dict]:
    """The same rule as a parameterized SQL WHERE clause (Postgres), for the pgvector store."""
    if not (claims.roles & READING_ROLES) or not claims.countries:
        return "FALSE", {}
    allowed = [c.name for c in Clearance if c <= claims.clearance]
    where = (
        "(country = ANY(%(countries)s) OR country = 'ALL')"
        " AND (cardinality(teams) = 0 OR teams && %(teams)s)"
        " AND classification = ANY(%(classifications)s)"
        " AND effective_from <= %(as_of)s"
        " AND (effective_to IS NULL OR effective_to >= %(as_of)s)"
    )
    return where, {
        "countries": sorted(claims.countries), "teams": sorted(claims.teams),
        "classifications": allowed, "as_of": as_of,
    }
