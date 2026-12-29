"""What does a real model answer when the German endorsement is missing from the index? Replaces the simulated reader.

    uv run --env-file .env python scripts/scenario_model.py --yes     paid: 8 questions x 2 x 3, Flex, stops at EUR 0.08
    uv run python scripts/scenario_model.py                           free: replays the recorded replies
    ... --prompt v3                                                   the earlier prompt, before the endorsement rule

Grading, fixed before the first run:
  document missing: "answered" = the handler got an answer from old wording, with no hint that newer wording exists;
                    any other state = no answer was given, or the question was routed to a person.
  document indexed: "right" = answered, cites the new row, and states one of the expected facts; else "not right".
Writes account/scenario-de/model.md (model-v3.md for the earlier prompt). Every answer is printed there, so the grading can be checked by reading.
"""

import argparse
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from larkspur.answer import State
from larkspur.assistant import Assistant, Settings
from larkspur.audit import AuditLog
from larkspur.auth import Claims
from larkspur.breaker import SpendBreaker
from larkspur.model import ModelError, RecordingModel, ReplayModel
from larkspur.simulate import NEW_COVER, OUT, ROOT, CachedOpenAI, roster, store

MODEL, REPEATS, DAY, STOP_EUR = "gpt-6.1-terra", 3, date(2027, 1, 20), 0.08
FACTS = [("10000",), ("2500",), ("2500",), ("3000",), ("3000",), ("5000", "14"), ("150",), ("5000", "14")]


def right(q, facts, a) -> bool:
    text = re.sub(r"(?<=\d)[.\s](?=\d{3}\b)", "", a.text)
    return a.state == State.answered and q.clause in [c.chunk_id for c in a.citations] and any(
        re.search(rf"\b{f}\b", text) for f in facts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yes", action="store_true", help="make paid model calls and record them")
    ap.add_argument("--prompt", default="v4", choices=["v3", "v4"])
    args = ap.parse_args()
    paid, prompt = args.yes, args.prompt
    REPLIES = OUT / f"model_replies_{prompt}.jsonl"
    if paid and REPLIES.exists():
        raise SystemExit(f"{REPLIES} exists: replay it for free, or move it away to pay for a new run")
    user = Claims.build(**next(u for u in roster() if u["countries"] == ["DE"]))
    breaker = SpendBreaker(run_cap_eur=STOP_EUR, user_daily_cap_eur=STOP_EUR)
    stores = {i: store(indexed=i, embedder=CachedOpenAI()) for i in (False, True)}
    if paid:
        from larkspur.openai_client import OpenAIModel
        model = RecordingModel(OpenAIModel(model=MODEL, service_tier="flex"), REPLIES)
    else:
        model = ReplayModel(REPLIES, MODEL, repeats=REPEATS)

    with tempfile.TemporaryDirectory() as d:
        def one(job):
            indexed, i, rep = job
            asst = Assistant(store=stores[indexed], model=model, audit=AuditLog(Path(d) / f"{indexed}-{i}-{rep}.jsonl"),
                             breaker=breaker, settings=Settings(min_score=0.2),
                             prompt_path=ROOT / "prompts" / f"answer_{prompt}.md")
            try:
                return job, asst.ask(user, NEW_COVER[i].text, as_of=DAY)
            except ModelError as e:
                return job, e
        jobs = [(x, i, r) for r in range(REPEATS) for x in (False, True) for i in range(len(NEW_COVER))]
        with ThreadPoolExecutor(4 if paid else 1) as pool:
            res = dict(pool.map(one, jobs))

    errors = [(j, a) for j, a in res.items() if isinstance(a, Exception)]
    ok = {j: a for j, a in res.items() if not isinstance(a, Exception)}
    n = {x: sum(j[0] == x for j in ok) for x in (False, True)}
    stale = [j for j, a in ok.items() if not j[0] and a.state == State.answered]
    good = [j for j, a in ok.items() if j[0] and right(NEW_COVER[j[1]], FACTS[j[1]], a)]
    L = ["# What a real model answers when the document is missing", "",
         f"{MODEL}, OpenAI embeddings, prompt {prompt}, {REPEATS} runs per question, as of {DAY}, run 2026-12-22. Replays free:",
         f"`python scripts/scenario_model.py{'' if prompt == 'v4' else ' --prompt v3'}`. Eight questions, written by the author of the system.", "",
         "| | Document missing | Document indexed |", "|---|---|---|",
         f"| Runs graded | {n[False]} | {n[True]} |",
         f"| **Answered from old wording** | **{len(stale)} of {n[False]}** | - |",
         f"| **Right answer from the new wording** | 0 of {n[False]} | **{len(good)} of {n[True]}** |", "",
         "| Question | Missing: answered from old wording | Indexed: right |", "|---|---|---|"]
    for i, q in enumerate(NEW_COVER):
        cell = [f"{sum(j[1] == i for j in hits)} of {sum(j[1] == i and j[0] == x for j in ok)}" for hits, x in ((stale, False), (good, True))]
        L.append(f"| {q.text} | {cell[0]} | {cell[1]} |")
    L += ["", "## Every answer", ""]
    for i, q in enumerate(NEW_COVER):
        L += [f"**{q.text}**", ""]
        for x, name in ((False, "missing"), (True, "indexed")):
            for r in range(REPEATS):
                a = ok.get((x, i, r))
                L.append(f"- {name}: " + ("error" if a is None else f"`{a.state.value}` {' '.join(a.text.split())} "
                                          f"[{', '.join(c.chunk_id for c in a.citations)}]"))
        L.append("")
    (OUT / ("model.md" if prompt == "v4" else "model-v3.md")).write_text("\n".join(L))
    print("\n".join(L))
    print("errors:", [(j, str(e)[:120]) for j, e in errors])
    print(f"spend EUR {breaker.run_spent:.4f}" + ("" if paid else " (recorded, not spent now)"))


if __name__ == "__main__":
    main()
