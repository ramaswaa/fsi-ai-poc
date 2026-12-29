# Runbook (draft)

**Not proven in production.** There is no on-call rota. The AWS commands have never run against a real stack, and rollback was never
rehearsed. Response times are for the Head of Customer Operations to agree.

## Stop the assistant
Do this first if restricted text was shown, a claim decision was stated, or wrong answers are spreading. Handlers go back to the
documents.

| Where | Command |
|---|---|
| Local | `docker compose stop app` |
| AWS | `cd infra/aws && aws ecs update-service --cluster "$(terraform output -raw cluster)" --service "$(terraform output -raw service)" --desired-count 0` |

**Do not switch to the mock model as a safe mode.** It returns the first clause it finds as the answer.

## What went wrong?
| Sign | Look at | Do |
|---|---|---|
| Users get 503 | `error` lines in the audit log; OpenAI's status page | Wait or tell users. There is no automatic fallback model |
| Users get 429 | `breaker` lines: one user, or the whole run? | Find out whether it is real use or a loop before raising a cap |
| Users get 401 | Identity provider, token expiry, issuer and audience settings | Fix the setting. Never turn verification off |
| Thumbs-up falls or "no source" rises in one country | `uv run python -m larkspur.index --check` | [German example](../account/scenario-de/README.md) |
| Outdated answer | Cited clause ids in the audit log, then the index check | Index the right document. If it is spreading, stop the assistant |
| Slow answers | Traces: search time or model time? | Fix the slow part before changing the model |
| Cost per answer jumps | Tokens per answer, model name | Check for a prompt or model change |

## Suspected leak or stated decision
1. Stop the assistant.
2. Save the audit log and check it is intact:
   `uv run python -c "from pathlib import Path; from larkspur.audit import verify; print(verify(Path('var/audit.jsonl')))"`.
   `(True, None)` means intact.
3. Tell the CISO. Tell the DPO as well if personal data is involved; they decide on notification, and GDPR allows 72 hours at most.
4. Find the request by its id: the user, their countries, and the retrieved and cited clauses. Answer text is not stored, so ask the
   question again as a test user with the same access.
5. Write a failing test or eval case **before** the fix. Restart only when it passes.

## Undo a release
Prompt, model name, code and rules are all in git, so undoing means deploying the last good commit.
1. Find it: `git log --oneline`. Check that commit out in a separate folder.
2. Run the tests and the [free gate](../account/handoff.md#checks-to-run) there.
3. Deploy: `docker compose up -d --build` locally, or `./up.sh --model <model>` in `infra/aws`.
4. If documents changed, index again with `--replace`, then run `--check`.

The AWS state file is local, so the separate folder needs a copy of it. Moving the state to shared storage would remove that step.

## Routine
| When | What |
|---|---|
| Daily, and after each document release | Index check. **Not scheduled yet** |
| Weekly | Health report; act on each alert |
| Monthly | Senior handlers check a random sample of answers; review who has access |
| Before a model or prompt change | [Model change policy](model-change-policy.md) |
