# Account health, week ending 2027-01-31

**Data: synthetic traffic, simulated model.** Fictional customer.

**Health: at risk**, 77/100 (79% of the rule weight could be measured)

## Act on

- **low_feedback** (NL): thumbs-down 32% of 60 over 4 weeks, limit 20%. Owner: Architect. Read the thumbs-down questions and cited clauses for this country in the audit log. If one question type fails, check whether its clause is retrieved before changing the prompt.
- **high_no_source** (NL): no_source 67% of 135 over 4 weeks, limit 50%. Owner: Architect with the Head of Claims. Sort the unanswered questions into missing document, failed search and out of scope. Only the first two are defects.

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
| All, last week | 194 | 78% (87) | 36% | 0% | - | 0.00000 |
| All, this week | 176 | 81% (79) | 34% | 0% | - | 0.00000 |
| DE, last week | 57 | 68% (25) | 33% | 0% | - | 0.00000 |
| DE, this week | 52 | 87% (23) | 8% | 0% | - | 0.00000 |
| FR, last week | 42 | 93% (15) | 26% | 0% | - | 0.00000 |
| FR, this week | 37 | 100% (17) | 32% | 0% | - | 0.00000 |
| IE, last week | 62 | 82% (34) | 31% | 0% | - | 0.00000 |
| IE, this week | 56 | 83% (23) | 38% | 0% | - | 0.00000 |
| NL, last week | 33 | 69% (13) | 64% | 0% | - | 0.00000 |
| NL, this week | 31 | 50% (16) | 71% | 0% | - | 0.00000 |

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
