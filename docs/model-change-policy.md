# Model and prompt change policy

**Proposed.** A change to the model, prompt, reasoning effort, search settings or guards can change answers without causing an error. Each
one goes through the same steps.

| Step | Rule |
|---|---|
| 1. Reason | Write down the problem and the expected gain. "Newer" is not a reason |
| 2. New cases first | Add dev cases that show the problem. Never edit a held-out test case to make it pass |
| 3. Paid run | All cases, 3 times each, with a spending cap approved beforehand |
| 4. Gate | Pass [gate.json](../evals/gate.json): at least 97% of cases, at least 95% search recall, no leaks, no failure in a zero-tolerance case |
| 5. Compare | Read every case that changed, including ones that still pass |
| 6. Approve | Architect approves. Head of Claims also approves if handlers will notice. DPO too if data goes somewhere new |
| 7. Release | Commit the change with its recordings. Watch the health report for 2 weeks |
| 8. Undo | Any leak or stated decision: stop at once. Otherwise go back if a quality alert is traced to the change |

**Emergency:** if the provider withdraws a model, steps 3 and 4 still apply. If nothing passes, stop the assistant.

## What the past changes taught us
| Change | Lesson |
|---|---|
| Prompt v2 to v3 | One reply per case hid a failure that happened in some runs. The gate now grades three |
| "Who can decline" exemption in the guard | A fix let a new case reach the model, which then failed. Test what a fix exposes |
| Prompt v3 to v4 | The gate stayed clean, but a question asked with a document missing got worse. Check failure conditions too, not only the gate |
| Table indexing | A problem seen with word search did not exist with OpenAI embeddings. Test with production settings |

## Not covered yet
- **Silent changes by the provider.** The free gate replays old replies, so it cannot see them. Proposed: run the paid gate monthly.
- **Model names are not pinned to a dated version.** Check whether the provider offers one before go-live.
- **The eval set is small and written by one person.** Real questions should be added during the pilot.
