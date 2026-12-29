# Memo 3: a document missing from the index causes no error

**Observed.** In the [German scenario](../scenario-de/README.md) a policy endorsement took effect but was never added to the index.
Search still returned related older clauses. The only sign was handlers' feedback.

**Why it matters.** In regulated work, "which wording is in force today?" is part of the question. Search ranks what it has and cannot say
what it lacks.

**What was measured, and what was not**

| | Result | Evidence |
|---|---|---|
| Right clause available, document missing | 0 of 8 questions | Certain by construction |
| Right clause retrieved once indexed, OpenAI embeddings | 8 of 8 | Measured |
| gpt-6.1-terra answers from old wording | **7 of 24 runs** | Measured on prompt v4: 3 of 8 questions. Prompt v3: 6 of 24 |
| gpt-6.1-terra gives no answer instead | 17 of 24 runs | Measured on prompt v4 |

So the model usually declines, which is right. Where old wording speaks to the question, it usually repeats it. Three of the 7
answers added that no special rule is named, but still gave the outdated amount.
It has no way to know better. Every answer: [model.md](../scenario-de/model.md).

**Workaround shipped.** `python -m larkspur.index --check` compares the index with a register of issued documents and looks 14 days ahead.
In the scenario it finds the gap 11 days before the document takes effect. Dates are also filtered at query time.

**What exists today.** This app uses Postgres, not OpenAI vector stores. Vector stores support attribute filters, including number ranges, so
effective dates can be filtered if the developer stores them. Files have an indexing status. I found no check for expected files that
were never added, and no built-in handling of effective dates per file.

**Ask**
1. A completeness check for vector stores: the developer supplies expected file ids or versions, and the API reports missing, changed and extra.
2. Optional `effective_from` and `effective_to` on a file, applied to search by default.

**How to judge it.** A deliberately removed file is reported before any user query, and an expired file is never returned.

**Limits.** One scenario, written by the author. A document missing from the developer's own list would still go unnoticed. Customers
whose document system already does this check would not need it.

Sources: [Retrieval](https://developers.openai.com/api/docs/guides/retrieval) (read in part),
[File search](https://developers.openai.com/api/docs/guides/tools-file-search)
