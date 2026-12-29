# Field-to-product memos

What building this assistant showed about the OpenAI API, written for a product team. **Drafts: not sent to anyone.**
Synthetic data and one author, so these are signals to check, not general failure rates.

| Memo | Observed | Ask | Priority |
|---|---|---|---|
| [1. Answers that answer nothing](01-answered-without-an-answer.md) | Wrong state in 7 of 9 runs of one question | A tested recipe and eval for "context does not answer this" | High |
| [2. Quotes the developer must check](02-unchecked-quotes.md) | 3 of 223 quotes not verbatim on the smallest model, 0 of 1,049 on the others | Checked source positions for text supplied in the prompt | Medium |
| [3. Missing documents are silent](03-silent-missing-documents.md) | With a document missing, 7 of 24 answers used outdated wording and nothing errored | A completeness and effective-date check for vector stores | Medium |

The rates are recomputed from committed recordings by `tests/test_memos.py` and `tests/test_simulate.py`.
OpenAI documentation was read on 2026-12-22. "Not found" means not found in the pages listed, not that a feature does not exist.
