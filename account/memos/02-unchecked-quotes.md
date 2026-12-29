# Memo 2: quotes from supplied text have to be checked by the developer

**Observed.** The app puts clauses in the prompt and asks for quotes copied character for character. Sometimes a quote is not in the clause.
Two of the three failures joined a reworded heading to the clause text. The third quoted the document's title instead of the clause.

**Why it matters.** A handler relies on policy wording. A quote that is nearly right looks the same as one that is right.

**How often** (every recorded reply, eval runs only)

| Model | Quotes | Not verbatim |
|---|---|---|
| gpt-6-luna | 223 | **3 (1.3%)** |
| gpt-6.1-terra | 833 | 0 |
| gpt-6.2-sol | 164 | 0 |
| gpt-6.3-astra | 52 | 0 |

This is rare, and all three failures were on the smallest model. None of them invented policy content.

**Workaround shipped.** The app looks for each quote in the clause text, ignoring spacing. If an `answered` reply contains a quote that fails,
the user gets `no_source`. That is safe but unhelpful: all three luna replies were lost this way.

**What exists today.** The citation guide covers text supplied in the prompt with markers that the developer asks for and parses. I found
no statement that the API checks them. File search returns `file_citation` annotations, whose documented example has a file id, file name
and index, but no source text or position in the source.

**Ask.** For text supplied in the prompt with block ids, return citations as `{block_id, start, end}`, checked by the API. The app would
then show the source text itself, so a misquote could not happen.

**How to judge it.** 100% of returned positions are valid, with no loss in answer quality, and developers can delete their own check.

**Limits.** Short clauses, so quoting is easy here. Long documents may be worse; that was not measured. Because the workaround is a few
lines, this is a convenience and safety request, not a blocker.

Sources: [Citation formatting](https://developers.openai.com/api/docs/guides/citation-formatting),
[File search](https://developers.openai.com/api/docs/guides/tools-file-search)
