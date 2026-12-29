# Portfolio: where the architect's time goes

**Larkspur is fictional but built. Accounts B to E are invented for this table: no work was done and no numbers exist.** They show how
one architect would choose between accounts.

| | Larkspur (insurer, IE) | B: retail bank (ES) | C: asset manager (LU) | D: payments firm (NL) | E: pension fund (DK) |
|---|---|---|---|---|---|
| **Use case** | Claims assistant, then FNOL triage | Complaint summaries and routing | Drafts for fund due-diligence questionnaires | Automatic account blocking on fraud signals | Member letters in plain language |
| **Priority** | **1: deepen** | **2: start** | **3: prepare** | **Decline as proposed** | **4: hand to a partner** |
| **Decision criterion** | Phase 2 conditions met | 50 labelled complaints show correct routing | An approved answer library exists | A person decides every block | A partner can deliver it from a template |
| **Owner at customer** | Head of Claims | Head of Complaints | Head of Client Reporting | Head of Risk | Head of Member Services |
| **Main blocker** | Reviews and cloud account | Personal data in free text | Past answers are scattered and contradict each other | Wants no human in the loop | Low volume |
| **Success measure** | Wrong answers in a checked sample | Share routed correctly first time | Share of drafts sent with small edits | Analyst time per alert, if rescoped | Share of letters approved unchanged |
| **Delivery need** | Deployment Engineering for go-live | Two-week proof of value | Customer cleans its library first | None until rescoped | Partner, plus one design review |
| **Adoption plan** | Ireland, then one country at a time | One complaints team, next to the current process | Two writers on one questionnaire type | Offer case summaries for analysts | Partner trains the letter team |
| **Architect time** | 50% | 25% | 10% | 5% | 10% |

## How the order was chosen
1. **Can a person check the output before it affects a customer?** If not, decline or rescope. This rules out D as proposed.
2. **Is there data to test with now?** B has it. C does not, so C prepares before it gets more time.
3. **Is there a named owner who feels the problem?** Without one, no pilot.
4. **Does it reuse what already works?** This is why FNOL is next at Larkspur: same users, documents and access rules.
5. **Does it need an architect?** E is useful but standard, so a partner should do it.

**What would change the order:** if Larkspur's reviews have no date after 6 weeks, B moves to first place. If D agrees that a person
decides, it joins the queue behind C.
