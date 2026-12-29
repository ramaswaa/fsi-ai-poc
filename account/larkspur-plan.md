# Account plan: Larkspur Assurance

**Fictional customer. Nothing here was agreed with a real person.** Targets marked *proposed* are the architect's starting
values. Weeks count from the pilot start, which has no date yet.

## Where the account stands
- **The assistant works on synthetic data.** gpt-6.1-terra passes the 114-case release gate, with no leaks.
- **It is not ready for real users.** 5 of 11 readiness items are proven ([readiness.json](readiness.json)). Security review,
  data protection assessment, service levels, runbook and rollback are open. Cloud deployment is blocked.
- **No real handler has used it.** All adoption numbers so far come from simulated traffic.

**The next decision:** the CISO and DPO agree to start their reviews, so that a pilot with real handlers can get a date.

## Goal
Claims handlers find the right clause faster, and never act on wording they should not see or that is out of date.
The model never approves, declines or values a claim.

**Value is not measured yet.** Before the pilot, time 30 real lookups done by hand. Without that baseline, no time saving can be
claimed later. Model cost is unlikely to decide the case: at about EUR 0.0012 per answer, 200 handlers asking 8 questions on 21
working days would cost about EUR 40 a month. The handler and question counts are assumptions, and hosting and support are extra.

## People
| Role | Cares about | Needed from them | Risk if ignored |
|---|---|---|---|
| Head of Claims (sponsor, proposed champion) | Correct, faster handling | Pilot handlers, a complete document register, labels agreed for the eval set | No adoption, and missing documents go unnoticed |
| CTO | Running cost, fit with existing systems | A cloud account that allows the services, a platform owner | Deployment stays blocked |
| CISO | Access control, attack paths | Security review | No go-live |
| DPO | Personal data, employee monitoring | Data protection assessment, view on usage reporting by country | No go-live, or adoption cannot be measured |
| Head of Customer Operations | Service levels, support load | Agreed service levels and a support route | Nobody owns a slow or failed service |
| Works council (Germany) | Monitoring of named staff | Early briefing: reports never name individuals | German rollout is delayed |
| One senior handler per country (champions, to be named) | Fewer interruptions | Review thumbs-down answers weekly | Quality problems are found late |

## Milestones
| When | Milestone | Done when | Owner |
|---|---|---|---|
| Before week 0 | Reviews and cloud | Security review and data protection assessment signed; stack deployed and destroyed cleanly once | CISO, DPO, Platform team |
| Before week 0 | Labels | Head of Claims' team has checked the eval labels, including the disputed ones in [model-choice.md](../docs/model-choice.md) | Head of Claims |
| Weeks 1-4 | Pilot: 10 home handlers in Ireland | Used in real work; every thumbs-down answer read within a week | Architect |
| Weeks 5-8 | Add Germany | German handlers active; index check runs daily | Head of Claims, Deployment Engineering |
| Weeks 9-12 | Add France and the Netherlands | All four countries above the minimum levels below | Head of Claims |
| Week 12 or later | Phase 2 decision | Every condition below is met | Head of Claims, with the architect |

Ireland goes first because one language and one country remove two sources of error. Germany is second because the
[endorsement incident](scenario-de/README.md) shows what to watch for there.

## Adoption priorities
1. **Start from a task, not a tool.** Train on the three lookups handlers do most, taken from the baseline timing.
2. **Make "no source" useful.** Each one is either a missing document or a question outside scope. Review them weekly with the
   Head of Claims.
3. **Close the loop.** Tell handlers what changed because of their thumbs-down.

## When Phase 2 starts
Phase 2 is first-notice-of-loss (FNOL) intake and triage. It starts only when **all** of these hold for the last 4 full weeks.
Levels are *proposed*.

| Condition | Level | Measured by | Today |
|---|---|---|---|
| Used | At least 60% of invited handlers active each week | Health report | No real users |
| Trusted, **in every country** | Thumbs-up at least 80%, from at least 40 ratings over the 4 weeks | Health report, added up by hand | No real users |
| Covered, **in every country** | "No source" at most 25% | Health report | No real users |
| Correct | At most 1 wrong answer in a random sample of 50 per country, checked by a senior handler | Manual review; the app cannot see this | Not started |
| Safe | No access leak, and no answer that states a claim decision | Release gate, incident log | Gate passes on synthetic cases |
| Alerts handled | Every health alert has a cause and an owner within 5 working days | Handoff tickets | Shown once, simulated |
| Ready | All readiness items proven | [readiness.json](readiness.json) | 5 of 11 |
| Next case defined | FNOL has a sponsor, an eval set and its own data protection assessment | Head of Claims, DPO | Not started |

- **Why minimum levels per country:** an average hides a weak country. In the simulation the Netherlands had 67% "no source" over four
  weeks. The first version of the health score missed it, because it only reacted to change; two level rules now flag it.
- **Why "alerts handled" and not "no alerts":** the rules raise a false alarm in 21% of calm simulated weeks. Four silent weeks in a
  row would mostly reward luck.
- **If a condition fails:** fix it and count 4 new weeks. Do not start Phase 2 to rescue Phase 1.

## Expansion after Phase 2
| Option | Why | Not before |
|---|---|---|
| FNOL intake and triage (**next**) | Same users, documents and access rules; saves typing and routing. A person confirms every triage result | Phase 2 conditions |
| Broker and customer questions | Larger audience | Wrong answers reach customers directly, so it needs its own eval set and legal review |
| Fraud scoring (**not planned**) | Often asked for | Needs reliable past outcomes, affects customers, and is hard to explain to them. The assistant already refuses to judge claims |

## Main risks
| Risk | Early sign | Response |
|---|---|---|
| A document in force is missing | Index check fails; thumbs-up falls in one country | [Handoff ticket](scenario-de/README.md) |
| Handlers treat an answer as a decision | Decision requests rise | Repeat the training; the block stays |
| Reviews take longer than planned | No date from CISO or DPO | Escalate to the CTO with one decision and a date |
| The champion leaves | Only one person attends reviews | Name a second champion in each country |

Who owns what after go-live: [handoff.md](handoff.md). Other accounts: [portfolio.md](portfolio.md).
