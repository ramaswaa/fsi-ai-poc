# Architecture and data flow

**Proof of concept, fictional customer, synthetic data.** The local stack runs. The AWS stack is written but was never deployed.

```mermaid
flowchart LR
  H[Handler] -->|question, token| A[App]
  I[Identity provider] -->|signed claims| A
  A --> G{Guards}
  G -->|decision, amount above authority| R[Routed to a person]
  G -->|redacted question| E[OpenAI embeddings]
  E --> S[(Postgres: access filter + row-level security)]
  S -->|only clauses this user may read| M[OpenAI model]
  M --> V{Quotes and wording checked}
  V -->|answer with quotes, or no source| H
  A --> L[(Audit log)]
  L --> W[Weekly health report]
```

## What happens to a question
1. The token is verified and reduced to one claim format: roles, countries, teams, authority, clearance.
2. The spend cap is checked, then known personal-data patterns are removed.
3. Requests for a claim decision, or for an amount above the user's authority, stop here.
4. Search runs only over clauses the user may read. The app filters, and the database applies the same rule again.
5. Instruction-like text in attachments and clauses is dropped.
6. The model returns a state, an answer and quotes. Quotes must match the clause text, and decision wording is blocked.
7. The result is logged and returned.

## Where data goes
| Data | Goes to | Kept |
|---|---|---|
| Question, redacted | OpenAI (embeddings and model) | By OpenAI for abuse monitoring, up to 30 days by default |
| Attachment, redacted | OpenAI model | Same. Not in our audit log |
| Clauses the user may read | OpenAI model | Same |
| Question vectors (no text) | Local cache file | No expiry set |
| Redacted question, state, clause ids, user id, cost | Audit log | No period set locally; 7 days in the AWS log group |
| Answer text | The user only | Not stored by the app |
| Rating and redacted comment | Audit log | As above |
| Counts, states, timings | Traces (local stack only) | Never question or document text |

## Choices and why
| Choice | Reason | Cost of it |
|---|---|---|
| Postgres with row-level security, not a hosted vector store | Access is enforced twice, and effective dates are part of the rule | We run the database |
| Five fixed answer states | Routing can be tested | Some answers are forced into a state |
| Deterministic checks around the model | They can be explained and tested | They miss paraphrases |
| Answer text not logged | Less personal data stored | A complaint must be reproduced by asking again |

Related: [threat model](threat-model.md), [data protection](dpia.md), [AI Act](ai-act.md), [runbook](runbook.md),
[model changes](model-change-policy.md), [model choice](model-choice.md).
