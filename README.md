# Larkspur claims assistant (proof of concept)

A claims-handler assistant for **Larkspur Assurance, a fictional EU insurer** (synthetic data only), designed
for production but never deployed: permission-aware retrieval, five explicit answer states, audit, tracing, spend
limits. No real customer, person or company is involved.

**Start here:** [write-up](docs/write-up.md) · [demo output](docs/demo-transcript.txt), or run the demo yourself
after `uv sync`: `uv run python scripts/demo.py` (free, offline, no API key).

## Run it locally (free, no API keys)

```bash
uv sync
uv run pytest -q                      # offline tests (Postgres tests skip)
docker compose up -d --build          # Postgres+pgvector, Keycloak, OTel collector, Jaeger, app
scripts/smoke.sh                      # real Keycloak tokens -> app -> pgvector with RLS -> traces
LARKSPUR_TEST_PG_OWNER_DSN=postgresql://larkspur_owner:owner-dev@localhost:5433/larkspur uv run pytest -q
docker compose down                   # add -v to delete the database and audit volumes
```

| Service | Local URL |
|---|---|
| App | http://localhost:8010 (`/healthz`, `/v1/me`, `/v1/ask`, `/v1/feedback`, `/v1/letters`) |
| Keycloak | http://localhost:8081 (admin / admin-dev; users from `corpus/data/users.json`, password `larkspur-dev`) |
| Jaeger | http://localhost:16686 |
| Postgres | localhost:5433 |

All passwords above are **local dev only**; the AWS deployment uses Cognito and Secrets Manager.

## Where things are

| Path | What |
|---|---|
| `corpus/generate.py` | Synthetic corpus (EN/DE/FR/NL) with access metadata and deliberate hard cases |
| `src/larkspur/auth.py` | One normalized claim contract from Keycloak and Cognito tokens |
| `src/larkspur/acl.py` | The access rule (Python) and the same rule as SQL |
| `db/001_schema.sql` | Schema + Row-Level Security: the database enforces the rule even if the app's query is wrong |
| `src/larkspur/assistant.py` | Question -> one of five states; deterministic checks before any model call |
| `src/larkspur/guard.py` | PII redaction, injection checks, decision-language checks |
| `src/larkspur/audit.py` | Hash-chained append-only audit log |
| `src/larkspur/letters.py` | Letters from approved templates only, returned as a diff |
| `src/larkspur/tracing.py` | OpenTelemetry; spans never carry question or document text |
| `src/larkspur/claude_client.py` | Claude adapter, for comparison evals only ([results](docs/model-choice.md)) |
| `src/larkspur/health.py` | Weekly account health from the audit log: adoption, quality, cost, readiness |
| `src/larkspur/freshness.py` | Finds documents in force, or soon in force, that are missing from the index |
| `docs/` | Architecture, threat model, data protection, AI Act note, runbook, model change policy, model choice |
| `account/scenario-de/` | The German endorsement incident: alert, diagnosis, fix, recovery, control run, handoff ticket |
| `account/` | Account plan, portfolio, handoff pack; health thresholds and readiness list |
| `account/memos/` | Field-to-product memos, with rates recomputed from recordings by a test |
| `infra/aws/` | Terraform for a short-lived AWS stack, with up, down and leftover-check scripts |
| `tests/` | Leak suite, IdP contract, states, RLS parity, API |

## Honest limits (so far)
- Tests, local runs and the weekly scenario use a simulated model. Real-model quality is measured only in the evals
  ([model choice](docs/model-choice.md)).
- No real users, and never deployed to a cloud.
- The same author wrote the corpus, the cases and the system.
