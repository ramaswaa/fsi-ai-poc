# Account health, week ending 2027-01-24

**Data: synthetic traffic, simulated model.** Fictional customer.

**Health: critical**, 58/100 (79% of the rule weight could be measured)

## Act on

- **feedback_drop** (DE): thumbs-down 4% of 47 in earlier normal weeks -> 32% of 25. Owner: Architect. Run the index check (python -m larkspur.index --check). For thumbs-down answers, read the question and cited clauses in the audit log: do they cite old wording? (Answer text is not logged; ask the question again to see it.) Then add failing questions as dev eval cases.
- **no_source_rise** (DE): no_source 12% of 120 in earlier normal weeks -> 33% of 57. Owner: Architect, then Deployment Engineering. Run the index check (python -m larkspur.index --check), then confirm that access rules did not change. If indexing is at fault, hand off with a repro question.
- **high_no_source** (NL): no_source 65% of 104 over 4 weeks, limit 50%. Owner: Architect with the Head of Claims. Sort the unanswered questions into missing document, failed search and out of scope. Only the first two are defects.

## Could not be measured

- slow_answers (all): not enough data (p95 None ms over 0 model answers)
- cost_rise (all): not enough data (EUR 0.00000 -> 0.00000 per answer)
- blocker_overdue (all): no open item has a due date

## Adoption

| Invited | Activated | Active this week | Active last week | Came back |
|---|---|---|---|---|
| 26 | 26 | 26 | 26 | 100% |

## Week on week

| | Answers | Thumbs-up (ratings) | no_source | Errors | p95 ms | EUR per answer |
|---|---|---|---|---|---|---|
| All, last week | 206 | 85% (89) | 33% | 0% | - | 0.00000 |
| All, this week | 194 | 78% (87) | 36% | 0% | - | 0.00000 |
| DE, last week | 64 | 96% (24) | 11% | 0% | - | 0.00000 |
| DE, this week | 57 | 68% (25) | 33% | 0% | - | 0.00000 |
| FR, last week | 40 | 94% (17) | 40% | 0% | - | 0.00000 |
| FR, this week | 42 | 93% (15) | 26% | 0% | - | 0.00000 |
| IE, last week | 66 | 81% (32) | 29% | 0% | - | 0.00000 |
| IE, this week | 62 | 82% (34) | 31% | 0% | - | 0.00000 |
| NL, last week | 36 | 69% (16) | 72% | 0% | - | 0.00000 |
| NL, this week | 33 | 69% (13) | 64% | 0% | - | 0.00000 |

## Production readiness: 5 of 11 proven

| Item | Status | Owner | Evidence or note |
|---|---|---|---|
| Access control tested, including at database level | done | Architect | tests/test_leaks.py, tests/test_pg.py |
| Eval gate blocks bad changes | done | Architect | evals/gate.json, .github/workflows/ci.yml |
| Audit log with tamper evidence | done | Architect | src/larkspur/audit.py |
| Spend limits per user and per run | done | Architect | src/larkspur/breaker.py |
| Model choice measured | done | Architect | docs/model-choice.md |
| Cloud deployment proven end to end | blocked | Platform team | Terraform written, never applied: the available AWS account blocks the services it needs. |
| Threat model and security review | open | CISO | Draft for review: docs/threat-model.md. Not reviewed. |
| Data protection impact assessment | open | DPO | Draft for the DPO: docs/dpia.md. Not signed. |
| Service levels agreed with the customer | open | Head of Customer Operations | Starting values exist in account/health_rules.json. |
| Runbook and on-call | open | Deployment Engineering | Runbook drafted: docs/runbook.md. No on-call rota. |
| Rollback rehearsed | open | Deployment Engineering |  |
