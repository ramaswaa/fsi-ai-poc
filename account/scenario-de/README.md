# Scenario: the German endorsement that was never indexed

**Synthetic traffic, simulated model, fictional customer.** Retrieval, access rules, audit log and health rules are the
real code. Numbers: [numbers.md](numbers.md). Reports: [week 3](health-week3.md), [week 4](health-week4.md).
The eight questions were also asked of a real model: [every answer](model.md).
Regenerate with `python -m larkspur.simulate` (about 30 seconds, free).

## What happened
1. **15 January 2027:** endorsement DE-HOME-END-02 takes effect and adds four covers. Nobody added it to the index.
   Nothing errors.
2. **Week 3:** German handlers ask about the new cover. German thumbs-up falls from 96% to 68% and `no_source` rises from 11% to 33%.
   Both change rules fire for Germany and for no other country.
3. **The worse half is hard to see:** 9 of 57 German answers that week were confident and wrong. Asked whether slow leaks are now
   covered, the assistant quotes the old wording, which says no. The new endorsement says yes, up to EUR 5,000.
4. **Diagnosis:** the thumbs-down answers cite only old documents, and `python -m larkspur.index --check` names the missing one.
   Better search would not help: with OpenAI embeddings and no document, 0 of 8 questions get a right answer.
5. **Fix:** index the document. With the simulated reader, 8 of 8 are then right with OpenAI embeddings and 7 of 8 with word search.
6. **Week 4:** German thumbs-up is 87%, `no_source` 8%, no wrong answers, and the German alerts clear. In the control run (same people,
   same questions, no fix) both stay on. The Netherlands stays flagged for a separate, older problem: word search misses a common
   Dutch question.
7. **Prevention:** the check looks 14 days ahead. Run on 4 January, it finds the gap 11 days before the document takes effect.

## What the real model did
gpt-6.1-terra with OpenAI embeddings, each question asked 3 times. Prompt v3 had no rule for endorsements; v4 says an endorsement
overrides the wording it amends. Every answer: [v3](model-v3.md), [v4](model.md).

| | v3, missing | v4, missing | v3, indexed | v4, indexed |
|---|---|---|---|---|
| Answer from old wording | **6 of 24** | **7 of 24** | 0 | 0 |
| New wording given as the answer | 0 | 0 | 15 of 24 | **24 of 24** |
| Old and new wording quoted, sent to a senior handler | 0 | 0 | 9 of 24 | 0 |
| No answer given | 18 of 24 | 17 of 24 | 0 | 0 |

- **The danger is real but smaller than simulated.** The author guessed 3 misleading questions; on v3 the model fell for 2.
- **On v3, indexing the document was not a complete fix.** For 3 questions the model did not say that the endorsement wins. v4 fixes that.
- **v4 does not help when the document is missing.** It now also answers the aquarium excess question from old wording, 3 of 3 times:
  EUR 300, adding that no special rule for aquariums is named. The right figure is EUR 150. Only the index check prevents this.
- **These questions shaped the rule,** so 24 of 24 is not independent evidence. Four new test questions on this endorsement (t66-t69) also
  passed 3 of 3 each.
- **To confirm with the Head of Claims:** an endorsement always overrides the wording it amends. The project adopted this as a
  working rule; a real insurer must decide it.

## Handoff ticket to Deployment Engineering
| | |
|---|---|
| Problem | A document in force can be missing from the index without any error |
| Repro | As a German home handler, date 20 January 2027, ask "Allmählich austretendes Leitungswasser, ist das jetzt versichert?" It cites DE-HOME-PW-2026, clause 2.1 (not covered). Expected: DE-HOME-END-02, row 4 (covered up to EUR 5,000 if reported within 14 days of discovery) |
| Fix now | `python -m larkspur.index --later --replace`, then `python -m larkspur.index --check` must report 0 gaps |
| Prevent | Run the check every day and after each document release; exit code 1 alerts the on-call engineer. **Not scheduled anywhere yet** |
| Success measure | 0 gaps for 14 days ahead, and the German quality rules stop firing in the next full week |
| Rollback | Not needed for the check, which only reads. For the document: re-index the previous set with `--replace` |
| Owner | Deployment Engineering runs the check. Head of Claims keeps the document register complete. The architect keeps the health report and closes the ticket on the success measure |

## What this does not prove
- **Weekly traffic is simulated**, with word search and a "perfect reader" model. The real model was only asked the eight questions.
- **The check is only as good as the document register.** A document nobody registered is still invisible.
- **The same author** wrote the documents, the questions, the simulation and the fix.
- **The alert is not perfect.** Over 300 simulated months it always flagged this problem in its first week, but it also raised a false
  alarm in 21% of weeks when nothing was wrong.

## Earlier version
This scenario first blamed the way tables are indexed. A check with OpenAI embeddings showed that problem would not occur in
production ([embeddings.md](embeddings.md)), so the scenario was rebuilt on a failure that does not depend on the search method.
