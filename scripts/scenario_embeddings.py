"""An earlier version of the DE scenario blamed the way tables are indexed. Does that problem also exist with OpenAI embeddings? Retrieval only, no model calls.

    uv run --env-file .env python scripts/scenario_embeddings.py --yes     paid once (about 20 short texts)
    uv run python scripts/scenario_embeddings.py                           free: replays the cached vectors

Same settings as the app and evals with OpenAI: k=6, min score 0.2. Writes account/scenario-de/embeddings.md.
"""

import argparse
from datetime import date

from larkspur.auth import Claims
from larkspur.corpus import DATA, load_chunks
from larkspur.embed import HashEmbedder
from larkspur.simulate import NEW_COVER, OUT, USUAL, CachedOpenAI, roster
from larkspur.store import MemoryStore

K, DAY = 6, date(2027, 1, 20)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yes", action="store_true", help="allow paid embedding calls for texts not cached yet")
    a = ap.parse_args()
    inner = None
    if a.yes:
        from larkspur.openai_client import OpenAIEmbedder
        inner = OpenAIEmbedder()
    openai = CachedOpenAI(inner)
    user = Claims.build(**next(u for u in roster() if u["countries"] == ["DE"]))
    usual = [q for q in USUAL["DE"] if q.clause and not q.attachment]

    def rank(store, q, floor):
        hits = [h for h in store.search(user, q.text, k=K, as_of=DAY) if h.score >= floor]
        want = (q.clause, q.clause.split("-row")[0])
        return next((i for i, h in enumerate(hits, 1) if h.chunk.chunk_id in want), None)

    res, readable = {}, {}
    for e, emb, floor in (("words", HashEmbedder(), 0.12), ("openai", openai, 0.2)):
        for split in (False, True):
            s = MemoryStore(emb, load_chunks(split_tables=split) + load_chunks(DATA / "docs_later.jsonl", split_tables=split))
            res[e, split] = [rank(s, q, floor) for q in NEW_COVER + usual]
            readable[split] = len(s.ranked_ids)
    cols = [("words", False), ("words", True), ("openai", False), ("openai", True)]
    n = len(NEW_COVER)

    def total(name, lo, hi, test):
        cells = [f"{sum(test(r) for r in res[c][lo:hi])} of {hi - lo}" for c in cols]
        return f"| {name} | " + " | ".join(cells) + " |"
    L = ["# Does the table problem exist with OpenAI embeddings?", "",
         f"Retrieval only, {CachedOpenAI.name}, top {K}, checked 2026-12-22. A German home handler can read {readable[False]} entries with the table as one",
         f"block and {readable[True]} with one entry per row. The number is the position of the right clause; - means not retrieved.", "",
         "| | Word match, one block | Word match, rows | OpenAI, one block | OpenAI, rows |", "|---|---|---|---|---|",
         total(f"**New cover: retrieved (top {K})**", 0, n, lambda r: r is not None),
         total("**New cover: in first place**", 0, n, lambda r: r == 1),
         total(f"**Usual questions: retrieved (top {K})**", n, n + len(usual), lambda r: r is not None),
         total("**Usual questions: in first place**", n, n + len(usual), lambda r: r == 1)]
    for i, q in enumerate(NEW_COVER + usual):
        L.append(f"| {q.text} | " + " | ".join(str(res[c][i] or "-") for c in cols) + " |")
    (OUT / "embeddings.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    if inner:
        print(f"\npaid tokens: {inner.tokens_used} = USD {inner.tokens_used * 0.02 / 1e6:.7f}")


if __name__ == "__main__":
    main()
