# What it takes to make a claims assistant safe to roll out

A proof of concept for **Larkspur Assurance, a fictional EU insurer**. All data is synthetic, and one person wrote the documents, the
tests and the system.

## The problem
Claims handlers in four countries look up policy wording, procedures and authority limits. A wrong answer can cost a customer their
claim. So the hard part is not answering. It is knowing when not to answer, who may see what, and noticing when quality drops.

## What it does
A handler asks a question and always gets exactly one of five results: a cited answer, unclear wording, conflicting national
rules, outside your authority, or no approved source. Three of them send the question to a named role.

- **The model never decides a claim.** Rules stop the requests to approve or decline that they recognise, and amounts above the
  handler's limit, before the model is called. Rephrased requests can get past them, so the prompt forbids decisions too, and the
  model's answer is checked afterwards.
- **Access is enforced twice,** in the search and by the database itself.
- **Every quote must match the source text,** or the answer is withheld.

## What was measured
| | Result |
|---|---|
| Release test set | 114 of 114 cases, each run 3 times, on gpt-6.1-terra |
| Access leaks | 0 |
| Cost per answer | About EUR 0.0012 at standard prices |
| Model choice, on 65 held-out cases | Same as the flagship, at about 1/16 of the cost per call |

A perfect score mostly says the test set is now too easy. It is small, and prompts were fixed after failures in it.

## Three things that went wrong
**1. The tests passed while the model was failing.** One question got the wrong label in one of three runs. The free test replayed only the
last recorded reply, so it passed. It now grades all three. A new question showed how common the mistake was: the old prompt got 2 of 9
runs right, the new one 10 of 10.

**2. My first incident was not real.** I built a scenario in which a table was hard to search. Then I tested it with the embeddings planned for production,
and the problem vanished: 8 of 8 questions worked. I rebuilt the scenario around a failure that no search method can fix: a new
policy endorsement that nobody added to the index.

**3. That failure is quiet.** With the endorsement missing, the model gave answers from the old wording in 7 of 24 runs, and nothing errored. The fix is a
daily comparison between the index and the list of issued documents. In the scenario it finds the gap 11 days before the document takes
effect. Improving the prompt did not help here; it added one more outdated answer.

## Running it as an account
A weekly report turns the audit log into adoption, quality and cost per country, without naming individuals. In simulation it caught the
German incident in its first week. It also raised a false alarm in 21% of calm weeks. The first version missed the Dutch team, which was
poor from the start, because it only looked for change.

The next use case, claims intake, starts only when eight conditions hold for four weeks. Today they do not.

## What is not done
- **No real users, and no cloud deployment.** The Terraform is written but was never applied.
- **5 of 11 readiness items are proven.** The security review, data protection assessment, service levels, runbook and rollback are open.
- **Names, addresses and health details are not removed from questions.** That has to be solved before any real data is used.
- **The governance documents are unsigned drafts.**

## Look further
[Demo output](demo-transcript.txt) · [Architecture](architecture.md) · [Model choice](model-choice.md) · [The German incident](../account/scenario-de/README.md) ·
[Account plan](../account/larkspur-plan.md) · [Product memos](../account/memos/README.md) · [Threat model](threat-model.md)
