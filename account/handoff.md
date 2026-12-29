# Handoff pack: Larkspur claims assistant

From the architect to Deployment Engineering, or a delivery partner. **Fictional customer. The handoff has not happened**, and the
"Not ready" list below must be empty before it does.

## In one minute
Handlers ask a question and get one of five states: an answer with quotes, unclear wording, a conflict between countries, outside
their authority, or no source. Access rules apply before search and again inside the database. The model never decides a claim.
Code map and local setup: [README](../README.md).

## Who owns what after go-live
| Area | Deployment Engineering or partner | Architect | Customer |
|---|---|---|---|
| Running the service, on-call, rollback | **Owns** | Informed | Platform team provides the cloud account |
| Index and daily freshness check | **Owns** | Informed | Head of Claims keeps the document register complete |
| Eval gate in CI | Runs it on every change | **Owns the cases and pass rules** | Agrees the labels |
| Prompt or model change | Ships it | **Owns the decision**, with gate results | Informed |
| Access rules and user roles | Implements | Reviews | **Owns who may see what** |
| Weekly health report | Provides the audit log | **Owns it and the follow-up** | Head of Claims reviews it |
| Security and data protection sign-off | Provides evidence | Provides evidence | **CISO and DPO own it** |
| Scope: what the assistant may answer | - | Advises | **Head of Claims owns it** |

## Rules that must not be weakened
1. Access is filtered before ranking, and by Row-Level Security in the database.
2. Decision requests are blocked before the model, and decision language is blocked after it.
3. Every quote is checked against the clause text before it is shown.
4. No release if the gate reports a leak or fails a zero-tolerance case.
5. Usage reports never name individuals.

## Checks to run
| Check | Command | Good result |
|---|---|---|
| Tests | `uv run pytest -q` | All pass; database tests skip without Postgres |
| Release gate, free | `uv run python evals/run.py --model gpt-6.1-terra --replay --split all --out runs/eval/check` then `uv run python evals/gate.py runs/eval/check` | Gate passes |
| Missing documents | `uv run python -m larkspur.index --check` (needs the database) | 0 gaps, exit code 0 |
| Account health | `uv run python -m larkspur.health --audit <audit file> --label <source>` | Report written; act on what fired |
| Cloud plan | `cd infra/aws && ./up.sh --plan` | Plan shown, nothing created |

A changed prompt has no recorded replies, so the free gate fails until a paid run records them. That is intended.

## Not ready
| Gap | Owner |
|---|---|
| Never deployed to a cloud. The Terraform passes offline checks only | Platform team, Deployment Engineering |
| The [runbook](../docs/runbook.md) is a draft; there is no on-call rota and rollback was never rehearsed | Deployment Engineering |
| Freshness check is not scheduled | Deployment Engineering |
| [Threat model](../docs/threat-model.md) and [data protection assessment](../docs/dpia.md) are drafts, not reviewed or signed | CISO, DPO |
| Service levels are not agreed. Starting values: [health_rules.json](health_rules.json) | Head of Customer Operations |
| On Cognito, user ids are random, so the invited-user list must be exported from there | Deployment Engineering |
| The assistant treats an endorsement as overriding the wording it amends (prompt v4). This is a working rule, not confirmed | Head of Claims |

## The handoff is accepted when
- [ ] The "Not ready" list is empty.
- [ ] The receiving team has deployed, rolled back and destroyed the stack without the architect's help.
- [ ] The receiving team has worked the [German endorsement ticket](scenario-de/README.md) from alert to fix as an exercise.
- [ ] Each customer owner above has been named and has agreed.

The architect stays on call for questions for 4 weeks (*proposed*), then moves to the weekly health review only.
