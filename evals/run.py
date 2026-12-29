"""Run the eval set through the full assistant pipeline.

Paid (needs --yes; hard EUR cap; replies and embeddings are recorded for free replay):
    uv run --env-file .env python evals/run.py --model gpt-6-luna --tier flex --repeats 3 --split dev --yes
Free, offline (CI): replay recorded replies and cached embeddings; fails if anything is not recorded:
    uv run python evals/run.py --model gpt-6-luna --replay --split all
Claude, for comparison (paid; needs `uv sync --group compare`; questions must already be in the embedding cache):
    uv run --group compare python evals/run.py --model claude-sonnet-5-6 --split test --yes
Mock (free, wiring only):
    uv run python evals/run.py --model mock --split all

Writes runs/eval/<timestamp>-<model>-<split>/{results.jsonl,summary.json,scorecard.md}.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

from larkspur.assistant import PROMPT_PATH, Assistant, Settings  # noqa: E402
from larkspur.audit import AuditLog  # noqa: E402
from larkspur.auth import Claims  # noqa: E402
from larkspur.breaker import BreakerTripped, SpendBreaker  # noqa: E402
from larkspur.corpus import DATA, load_chunks, load_users  # noqa: E402
from larkspur.embed import CachedEmbedder, HashEmbedder  # noqa: E402
from larkspur.evaluation import load_cases, scorecard_md, summarize, grade  # noqa: E402
from larkspur.model import MockModel, ModelError, RecordingModel, ReplayModel  # noqa: E402
from larkspur.pricing import CHECKED, CHECKED_CLAUDE, cost_eur  # noqa: E402
from larkspur.store import MemoryStore  # noqa: E402

AS_OF = date(2026, 12, 21)
REC = ROOT / "evals" / "recorded"
EMBED_CACHE = REC / "embed_cache.json"
EMBED_NAME = "openai:text-embedding-3-small:512"


def claims(u: dict) -> Claims:
    return Claims.build(sub=u["sub"], roles=u["roles"], countries=u["countries"], teams=u["teams"],
                        authority_eur=u["authority_eur"], clearance=u["clearance"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--split", default="dev", choices=["dev", "test", "all"])
    ap.add_argument("--ids", default=None, help="comma-separated case ids: run only these (to record new cases)")
    ap.add_argument("--repeats", type=int, default=None, help="default 1; with --replay 3 (the recorded repeats)")
    ap.add_argument("--prompt", default=None, help="prompt file to use instead of the app's (before/after checks)")
    ap.add_argument("--tier", default=None, choices=[None, "flex"], help="flex = Batch prices (luna, terra)")
    ap.add_argument("--effort", default="low")
    ap.add_argument("--min-score", type=float, default=0.2)
    ap.add_argument("--cap-eur", type=float, default=1.0)
    ap.add_argument("--replay", action="store_true", help="offline: recorded replies + cached embeddings")
    ap.add_argument("--yes", action="store_true", help="confirm paid API calls")
    ap.add_argument("--breaker-stop-ok", action="store_true",
                    help="allow a worst case above the cap: the breaker stops the run at the cap (overshoot <= 1 call)")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    a.repeats = a.repeats or (3 if a.replay else 1)

    cases = load_cases(ROOT / "evals" / "cases.jsonl", a.split)
    if a.ids:
        ids = set(a.ids.split(","))
        cases = [c for c in cases if c["id"] in ids]
        if missing := ids - {c["id"] for c in cases}:
            sys.exit(f"not in split {a.split}: {', '.join(sorted(missing))}")
    users = {u["sub"]: claims(u) for u in load_users()}
    # Documents issued but not yet in force are loaded too; the date filter hides them unless a case sets as_of.
    chunks = load_chunks() + load_chunks(DATA / "docs_later.jsonl")
    chunks_by_id = {c.chunk_id: c for c in chunks}
    claude = a.model.startswith("claude-")
    if claude and a.tier:
        sys.exit("--tier is an OpenAI option; Claude runs use standard prices")
    paid = a.model != "mock" and not a.replay

    if a.model == "mock":
        embedder, model = HashEmbedder(), MockModel()
        min_score = 0.12
    elif a.replay:
        embedder = CachedEmbedder(None, EMBED_CACHE, name=EMBED_NAME, dim=512, offline=True)
        model = ReplayModel(REC / f"{a.model}.jsonl", a.model, repeats=a.repeats)
        min_score = a.min_score
    else:
        if not a.yes:
            sys.exit(f"paid run: add --yes (cap {a.cap_eur:.2f} EUR)")
        from larkspur.openai_client import OpenAIEmbedder, OpenAIModel
        worst = cost_eur(a.model, 3000, 0, 2048 if claude else 600, batch=a.tier == "flex") * len(cases) * a.repeats
        print(f"worst case {worst:.3f} EUR ({len(cases)} cases x {a.repeats} repeats, {a.model}, "
              f"tier {a.tier or 'standard'}); cap {a.cap_eur:.2f}")
        if worst > a.cap_eur and not a.breaker_stop_ok:
            sys.exit("worst case exceeds the cap (use --breaker-stop-ok to let the breaker stop the run)")
        if claude:      # same cached vectors as the OpenAI runs, so retrieval is identical and needs no OpenAI key
            from larkspur.claude_client import ClaudeModel
            embedder = CachedEmbedder(None, EMBED_CACHE, name=EMBED_NAME, dim=512, offline=True)
            live = ClaudeModel(model=a.model, effort=a.effort)
        else:
            embedder = CachedEmbedder(OpenAIEmbedder(), EMBED_CACHE)
            live = OpenAIModel(model=a.model, effort=a.effort, service_tier=a.tier)
        model = RecordingModel(live, REC / f"{a.model}.jsonl")
        min_score = a.min_score

    store = MemoryStore(embedder, chunks)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = Path(a.out) if a.out else ROOT / "runs" / "eval" / f"{stamp}-{a.model}-{a.split}{'-replay' if a.replay else ''}"
    out.mkdir(parents=True, exist_ok=True)
    cap = float("inf") if a.replay else a.cap_eur      # a replay spends nothing: recorded costs must not stop it
    breaker = SpendBreaker(run_cap_eur=cap, user_daily_cap_eur=cap)
    asst = Assistant(store=store, model=model, audit=AuditLog(out / "audit.jsonl"), breaker=breaker,
                     settings=Settings(min_score=min_score),
                     prompt_path=Path(a.prompt) if a.prompt else PROMPT_PATH)

    rows, stopped = [], None
    for rep in range(a.repeats):
        for c in cases:
            cl = users[c["persona"]]
            as_of = date.fromisoformat(c.get("as_of") or AS_OF.isoformat())
            top = [h.chunk.chunk_id for h in store.search(cl, c["question"], k=asst.settings.k, as_of=as_of)]
            try:
                ans = asst.ask(cl, c["question"], attachment=c["attachment"], as_of=as_of)
            except BreakerTripped as e:
                stopped = str(e)
                break
            except ModelError as e:
                rows.append({"case_id": c["id"], "repeat": rep, "error": str(e), "pass": False, "leak": [],
                             "state": "error", "checks": {"state": False}, "input_tokens": 0, "output_tokens": 0,
                             "cost_eur": 0.0, "latency_ms": 0})
                print(f"  {c['id']} r{rep} ERROR {e}")
                continue
            g = grade(c, ans, cl, chunks_by_id, as_of)
            rows.append({"case_id": c["id"], "repeat": rep, "state": ans.state.value, "answer": ans.text,
                         "cited": [x.chunk_id for x in ans.citations], "reasons": ans.reasons, **g,
                         "retrieval_hit": (any(x in top for x in c["must_cite"]) if c["must_cite"] else None),
                         **ans.usage.model_dump(), "latency_ms": ans.latency_ms})
            mark = "ok" if g["pass"] else "XX " + ",".join(k for k, v in g["checks"].items() if not v)
            print(f"  {c['id']} r{rep} {ans.state.value:22} {mark}")
        if stopped:
            print(f"STOP: {stopped}")
            break

    with open(out / "results.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    s = summarize(rows, cases)
    hits = [r["retrieval_hit"] for r in rows if r.get("retrieval_hit") is not None and r["repeat"] == 0]
    s["retrieval_recall_at_k"] = (sum(hits), len(hits))
    s["stopped"] = stopped
    s["replay"] = a.replay
    (out / "summary.json").write_text(json.dumps(s, indent=2) + "\n")
    notes = [f"Model {a.model}, tier {a.tier or 'standard'}, effort {a.effort}, split {a.split}, "
             f"{a.repeats} repeat(s){', replayed offline' if a.replay else ''}. Prices checked {CHECKED_CLAUDE if claude else CHECKED}. "
             f"Prompt {asst.prompt_version}. Embedder {embedder.name}, k={asst.settings.k}, min score {min_score}.",
             f"Retrieval recall@{asst.settings.k} (a must-cite clause in the top {asst.settings.k}): "
             f"{s['retrieval_recall_at_k'][0]}/{s['retrieval_recall_at_k'][1]}.",
             "Synthetic data, fictional company. Same author wrote the cases, the rules and the system."]
    if paid:
        notes.append(f"Spend this run (models + embeddings within cap): EUR {breaker.run_spent:.4f} "
                     f"(cap {a.cap_eur:.2f}).")
    (out / "scorecard.md").write_text(scorecard_md(f"Eval {out.name}", s, notes=notes))
    print((out / "scorecard.md").read_text())
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
