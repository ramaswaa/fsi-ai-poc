# Memo 1: the model reports "answered" when it answered nothing

**Observed.** The app asks for one of four states in a strict JSON schema. A German home handler asks "Who values a claim?". No document
they can read says. gpt-6.1-terra replies in the right words but with the wrong state:

> state: `answered`. "The assistant does not value claims. The context does not say who does."

**Why it matters.** The state drives routing. `no_source` tells the handler to look elsewhere and counts as a gap in the documents.
`answered` does neither.

**How often** (gpt-6.1-terra, low reasoning effort)

| Question | Prompt v2 correct | Prompt v3 correct |
|---|---|---|
| "Who values a claim?" (d37) | **2 of 9** | 10 of 10 |
| Three similar questions (d35, d36, d38) | 30 of 30 | 30 of 30 |

It is concentrated: one question fails most of the time and three similar ones never do. One held-out question (t35) also failed 1 of 3
live runs on v2. The failing question has a nearby clause about what the assistant itself does not do.

**Workaround shipped.** Prompt rule 5 (rule 6 since v4) now says that a clause which only mentions the topic is not a partial answer. The new prompt also
passed the full set, 312 of 312 runs. Three replies per case are now graded, because a single reply hid the problem.

**What exists today.** Structured Outputs guarantees the shape of the reply, and refusals have their own signal. I found no signal for
"the supplied context does not answer this".

**Ask**
1. A documented, tested prompt and schema pattern for this case, with an example eval that separates *mentions the topic* from
   *answers the question*.
2. Longer term, a signal for unanswerable context that is separate from a safety refusal.

**How to judge it.** On a set of topic-only questions, the wrong-state rate falls without more false "no source" on real partial answers.
Both sides need measuring: our one check of the second kind (d39) passed 10 of 10 on v3.

**Limits.** Five questions, one model, one author. The fix may be slightly too strict: a French case with a disputed label (t24) now always
returns `no_source`.

Source: [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs) (read in part)
