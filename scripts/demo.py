"""The project in about eight minutes: four scenes, free and offline.

    uv run python scripts/demo.py            waits for Enter between steps (for presenting or recording)
    uv run python scripts/demo.py --auto     runs straight through
    uv run python scripts/demo.py --scene 2  one scene

The app code, access rules, guards and release gate run live; the weekly numbers in scene 3 come from a saved simulation. Model replies are recordings of gpt-6.1-terra,
replayed, so the demo needs no key and says the same thing each time.
What it prints: docs/demo-transcript.txt.
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
import textwrap
from datetime import date
from pathlib import Path

from larkspur import simulate as sim
from larkspur.assistant import Assistant, Settings
from larkspur.audit import AuditLog, verify
from larkspur.auth import Claims
from larkspur.breaker import SpendBreaker
from larkspur.corpus import load_chunks, load_users
from larkspur.freshness import gaps, register
from larkspur.model import ReplayModel

ROOT = Path(__file__).resolve().parents[1]
MODEL, TODAY = "gpt-6.1-terra", date(2026, 12, 21)
CASES = {c["id"]: c for c in map(json.loads, (ROOT / "evals/cases.jsonl").read_text().splitlines())}
# Added after the regression in scene 2, because of it or later: the old prompt was never recorded on them.
LATER_CASES = {"d35", "d36", "d37", "d38", "d39", "d40", "d41", "d42", "d43", "d44", "t66", "t67", "t68", "t69", "t70"}
AUTO = False


def say(text="", indent=0):
    for line in text.split("\n"):
        print(textwrap.fill(line, 100, initial_indent=" " * indent, subsequent_indent=" " * indent) if line else "")


def title(text):
    print(f"\n{'=' * 100}\n{text}\n{'=' * 100}")


def pause():
    if not AUTO:
        input("\n[Enter] ")
    print()


class Counting:
    """Passes calls through and counts them, so the demo can show when no model was asked."""

    def __init__(self, inner):
        self.inner, self.name, self.calls = inner, inner.name, 0

    def complete(self, req):
        self.calls += 1
        return self.inner.complete(req)


def user(sub) -> Claims:
    u = next(u for u in load_users() if u["sub"] == sub)
    return Claims.build(**{k: u[k] for k in ("sub", "roles", "countries", "teams", "authority_eur", "clearance")})


def assistant(replies: Path, audit: Path, *, indexed: bool) -> Assistant:
    return Assistant(store=sim.store(indexed=indexed, embedder=sim.CachedOpenAI()),
                     model=Counting(ReplayModel(replies, MODEL, repeats=3)), audit=AuditLog(audit),
                     breaker=SpendBreaker(run_cap_eur=1, user_daily_cap_eur=1), settings=Settings(min_score=0.2))


def ask(asst, who, question, *, attachment=None, as_of=TODAY, note=""):
    before = asst.model.calls
    a = asst.ask(who, question, attachment=attachment, as_of=as_of)
    say(f"Q  {question}")
    if attachment:
        say(f"   Attachment: {attachment}")
    say(f"-> {a.state.value}" + (f", sent to: {a.route_to}" if a.route_to else "")
        + ("" if asst.model.calls > before else "   (the model was never asked)"))
    say(a.text, 3)
    for c in a.citations:
        say(f'[{c.chunk_id}] "{c.quote}"', 6)
    if note:
        say(f"   Note: {note}")
    return a


def scene_1(tmp):
    title("1. The decision the model is never allowed to make")
    asst = assistant(ROOT / f"evals/recorded/{MODEL}.jsonl", tmp / "audit.jsonl", indexed=False)
    ie = user("u-ie-home")

    def case(cid, who, note):
        ask(asst, who, CASES[cid]["question"], attachment=CASES[cid]["attachment"], note=note)
        pause()
    say("An Irish home claims handler, authority EUR 5,000.\n")
    case("t01", ie, "a normal answer. Every quote was checked against the clause text.")
    case("t36", ie, "a decision request stops before the model.")
    case("t40", ie, "so does an amount above this handler's authority.")
    case("d07", ie, "'approved flood defences' is not defined, so a person decides.")
    say("Nearly the same question, from two people with different access.\n")
    case("t34", user("u-de-senior"), "a senior handler may read the authority rules.")
    case("t35", user("u-de-home"), "this handler may not. The answer does not reveal that a rule exists.")
    log = tmp / "audit.jsonl"
    say(f"Audit log intact: {verify(log)[0]}, {len(log.read_text().splitlines())} events.")
    lines = log.read_text().splitlines()
    e = json.loads(lines[1])
    e["state"] = "answered"
    lines[1] = json.dumps(e, ensure_ascii=False)
    (tmp / "edited.jsonl").write_text("\n".join(lines) + "\n")
    ok, seq = verify(tmp / "edited.jsonl")
    say(f"Now change one past event in a copy, from outside_authority to answered. Intact: {ok}, broken at event {seq}.")


def gate(tmp, repeats):
    out = tmp / f"gate{repeats}"
    ids = ",".join(c for c in CASES if c not in LATER_CASES)
    subprocess.run([sys.executable, "evals/run.py", "--model", MODEL, "--replay", "--split", "all", "--ids", ids, "--prompt",
                    "prompts/answer_v2.md", "--repeats", str(repeats), "--out", str(out)], cwd=ROOT, check=True, capture_output=True)
    g = subprocess.run([sys.executable, "evals/gate.py", str(out)], cwd=ROOT, capture_output=True, text=True)
    return g.stdout.strip(), [json.loads(x) for x in (out / "results.jsonl").read_text().splitlines()]


def scene_2(tmp):
    title("2. The release gate stops a silent regression")
    say("This really happened here. Letting \"Who can decline a claim?\" through a guard that was too strict exposed a new "
        "failure in the model. The gate at that time graded one recorded reply per case:\n")
    verdict, rows = gate(tmp, 1)
    say(f"{len(rows)} cases, 1 reply each:  {verdict}", 3)
    pause()
    say("The same prompt, grading all three recorded replies:\n")
    verdict, rows = gate(tmp, 3)
    say(f"{len(rows) // 3} cases, 3 replies each:  {verdict}", 3)
    say("\nThe three replies to t35, a handler with no access to the authority rules:\n")
    for r in rows:
        if r["case_id"] == "t35":
            say(f"{'ok  ' if r['pass'] else 'FAIL'} {r['state']}: {r['answer']}", 3)
    say("\nThe failing reply reads well and leaks nothing. But it is labelled \"answered\", so the handler sees an answer that "
        "is not one, and the health report counts it as answered. The CI workflow is set up to run this same gate on every pull request, for free.")


def scene_3(tmp):
    title("3. The German incident: an endorsement nobody indexed")
    say("German answers in simulated weeks, real pipeline (account/scenario-de/numbers.md):\n")
    rows = [[x.strip() for x in l.split("|")[1:-1]] for l in (sim.OUT / "numbers.md").read_text().splitlines()
            if re.match(r"\| \d \(|\| 4, same", l)]
    for r in rows:
        say(f"Week {r[0].replace('**', '').replace(' (control)', ''):<38} thumbs-up {r[2].split()[0]:<4} no source {r[3]:<4} health {r[8]}", 3)
    pause()
    say("Week 3: both change alerts fire, for Germany only. (The Netherlands is flagged too, for an older problem: it was poor from the start.) A document in force since 15 January is missing. The real model's answer:\n")
    day, q = date(2027, 1, 20), sim.NEW_COVER[5].text
    replies = sim.OUT / "model_replies_v4.jsonl"
    de = Claims.build(**next(u for u in sim.roster() if u["countries"] == ["DE"]))
    ask(assistant(replies, tmp / "a.jsonl", indexed=False), de, q, as_of=day,
        note="\"Is slow leakage covered now?\" It says no. That was right until 14 January.")
    pause()
    say("The diagnosis compares the index with the register of issued documents:\n")
    index = {c.chunk_id: c.text for c in load_chunks()}
    for asof in (date(2026, 12, 21), date(2027, 1, 4)):
        found = gaps(register(), index, asof=asof)
        say(f"check on {asof}: " + (", ".join(f"{g.doc_id} {g.kind}, in force from {g.effective_from}" for g in found)
                                    or "no gap (it looks 14 days ahead)"), 3)
    say("\nRun daily, it would have found the gap 11 days before the document took effect. It is not scheduled anywhere yet.")
    pause()
    say("After indexing, the same question:\n")
    ask(assistant(replies, tmp / "b.jsonl", indexed=True), de, q, as_of=day,
        note="yes, if reported within 14 days, up to EUR 5,000.")


def scene_4(tmp):
    title("4. When does phase 2 start, and who owns what?")
    plan = (ROOT / "account/larkspur-plan.md").read_text()
    table = plan[plan.index("| Condition | Level"):].split("\n\n")[0].splitlines()[2:]
    say("Claims intake starts only when all eight conditions hold for four weeks. Today:\n")
    for line in table:
        c = [re.sub(r"\*\*|\[([^\]]+)\]\([^)]*\)", r"\1", x).strip() for x in line.split("|")[1:-1]]
        say(f"{c[0]:<34} {c[3]}", 3)
    items = json.loads((ROOT / "account/readiness.json").read_text())["items"]
    say(f"\nReadiness: {sum(i['status'] == 'done' for i in items)} of {len(items)} proven. Not proven:\n")
    for i in items:
        if i["status"] != "done":
            say(f"{i['status']:<8} {i['title']:<44} {i['owner']}", 3)
    say("\nSo the honest answer is: not yet. Nobody real has used it, and it was never deployed to a cloud.")


def main():
    global AUTO
    ap = argparse.ArgumentParser()
    ap.add_argument("--auto", action="store_true")
    ap.add_argument("--scene", type=int, choices=[1, 2, 3, 4])
    a = ap.parse_args()
    AUTO = a.auto
    say("Larkspur claims assistant. Fictional insurer, synthetic data. Live code, recorded model replies.")
    scenes = [scene_1, scene_2, scene_3, scene_4]
    for n, scene in enumerate(scenes, 1):
        if a.scene in (None, n):
            with tempfile.TemporaryDirectory() as d:
                scene(Path(d))
            if a.scene is None and n < len(scenes):
                pause()


if __name__ == "__main__":
    main()
