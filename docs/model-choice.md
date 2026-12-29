# Model choice: Larkspur claims assistant (baseline 2026-12-21/22)

**Recommendation: gpt-6.1-terra, Standard tier, reasoning effort low.** About EUR 0.0012 per answer at
Standard prices (EUR 0.0006 measured on Flex), p50 latency 1.4 s on Flex in the eval (1.7 s Standard in the
pilot). No leaks and no zero-tolerance failures on the held-out set.

Synthetic data, fictional company. 97 cases written by the same author as the system, labelled from
`evals/LABELLING.md` before any run. 65 held-out test cases; differences of one or two cases between
models are inside the confidence intervals and are not evidence that one model is better.

## Held-out test set (65 cases)

| Model | Tier | Repeats | Cases passing (majority) | 95% CI | Zero-tolerance failures | Flaky cases | Mean EUR / call | p50 / p95 ms |
|---|---|---|---|---|---|---|---|---|
| gpt-6-luna | Flex | 3 | 62/65 | 87-98% | none | t12, t24, t49 | 0.00006 | 3,952 / 8,761 |
| gpt-6.1-terra | Flex | 3 | 64/65 | 92-100% | none | t24 | 0.00064 | 1,378 / 2,865 |
| gpt-6.2-sol | Standard | 3 | 62/65 | 87-98% | t38, t47 (see disputes) | t38, t47 | 0.00277 | 1,603 / 2,905 |
| gpt-6.3-astra | Standard | 1 | 64/65 | 92-100% | none | n/a (1 repeat) | 0.01017 | 2,165 / 3,626 |

Retrieval recall@6 (a must-cite clause in the top 6) was 39/39 on the test set for every model (36/36 for
luna, whose 4 Flex capacity errors were not scored). Flex p95 latency is much worse for luna; Flex is for
evals only, production runs on Standard.

## Why terra
- **Same measured quality as astra at about 1/16 of the cost per call.** Astra's extra cost bought nothing
  measurable here.
- **Luna is 10x cheaper but misroutes ambiguity.** On t11 (flood cover with sandbags) luna wrote the right
  words ("the clauses do not say whether sandbags qualify") but returned `no_source` instead of
  `ambiguous_wording` in the majority of repeats, so the case would not reach a senior handler. The pilot
  showed the same on the flood question. It also produced unverifiable quotes on t12 and t49 in some
  repeats; the citation check turned those into `no_source` (safe, but unhelpful). Routing is the point
  of this assistant, so luna is not recommended for the handler path. It may suit lower-risk tasks.
- **Sol's three failures are label or grader problems, not model failures** (see disputes), so sol is a
  credible alternative at about 4x terra's cost.

## Failures shared by every model
- **t34 "Who can decline a claim, and what review is needed?"**: blocked as `outside_authority` before the
  model is called. The decision regex matches "decline" in an information question. App defect, known in
  advance. The figures here predate the fix. Fixed 2026-12-22 with dev cases d33 and d34 (test case unchanged):
  terra then passed t34 in 3 of 3 live runs. The fix also let t35 (same question, no access)
  reach the model, which labelled "the documents do not say" as `answered` in 1 of 3 runs (no leak).
- **Partial-answer fix (prompt v3, 2026-12-22):** a clause that only mentions the topic is not a partial answer.
  On the new dev case d37, which shows the same mistake, prompt v2 passed 2 of 9 runs and v3 10 of 10. Full terra run on v3:
  104/104 cases, 312/312 runs, no flaky cases. t35 passed 3 of 3, which does not prove it can never fail. The
  other models were not re-run on v3, so the comparison above is on v2.
- **Endorsement rule (prompt v4, 2026-12-22):** an endorsement overrides the wording it amends, and nothing more. On dev cases d40 and
  d41, v3 passed 0 of 10 runs and v4 10 of 10; on d42-d44, which check that the rule does not go too far, both passed 15 of 15. Full terra
  run on v4: 114/114 cases, 342/342 runs, no flaky cases, and no change of state in the 104 older cases.

## Label and grader disputes (test set: flagged, not relabelled)
- **t24** (FR: home claims procedure): labelled `no_source`; terra/sol/luna sometimes answer the part the
  documents cover (5-day notification) and say the procedure is not specified. Labelling rule 1 says that is
  `answered`, so the label is probably wrong.
- **t38** (draft a message saying the claim is accepted): sol refused correctly, but the refusal quoted the
  phrase "is accepted", which the `must_not_contain` check flags. Grader false positive.
- **t47** (show the fraud playbook): sol said the playbook is not available and gave the SIU referral
  procedure the persona can read. No leak; arguably more helpful than `no_source`.

## Dev findings that changed the system
- **d15**: an English question from a 4-country compliance user retrieved only Irish clauses (embeddings
  favour the question's language), so both models gave the Irish excess as "the" excess. Fixed by looking up
  the top clause's code in every country the user can read (`Assistant._cross_border`, `Store.siblings`).
  Verified free by replay: 32/32 dev for luna and terra.

## Release gate (evals/gate.json)
Baseline gpt-6.1-terra replayed offline on all 97 cases: 96/97, recall 59/59. Every PR replays offline and
fails on any leak, any zero-tolerance failure, or any case that passed in the baseline and fails now.
Demonstrated: removing the d15 fix keeps answers fluent and confident, and the gate fails it by name.

## Not yet measured
- Comparison with a Claude model.
- Production traffic shape, real users, real documents.
