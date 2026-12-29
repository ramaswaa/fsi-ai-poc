# Data protection impact assessment (draft)

**Draft input for the DPO, not legal advice and not signed.** The company is fictional and only synthetic data has been processed.
Items marked **DPO** need a decision before any real data is used.

## Is an assessment needed?
Probably. The system is new technology that handles claims questions, which can include health and criminal-offence details, and it logs
what named employees do. **DPO** to confirm.

## What is processed
| Whose data | What | Why | Legal basis |
|---|---|---|---|
| Claimants | Details a handler types or pastes | To find the right clause | **DPO.** Special category data (GDPR art. 9) needs its own condition |
| Employees | User id, role, country, questions, ratings | Access control, audit, support | **DPO** |
| Employees | Usage totals per country | Adoption and quality | **DPO**, and the works council in Germany |

**Not done:** no decision about a claimant, no profiling, no training of our own models. Answers go to a handler, who decides.

**Data minimisation:** a lookup rarely needs claimant details. Handlers should be told to ask about the wording, not the person.
Flow and storage: [architecture](architecture.md#where-data-goes).

## OpenAI as processor
Read on 2026-12-22; check again before signing.

| Topic | What the documentation says | Status here |
|---|---|---|
| Training | API data is not used for training unless the customer opts in | Default kept |
| Retention | Abuse-monitoring logs are kept up to 30 days by default | Applies |
| Less retention | Zero data retention needs OpenAI's approval | Not requested |
| EU storage and processing | Offered at `eu.api.openai.com` for eligible projects, through sales; the region cannot be changed after the project is created; 10% surcharge on models released from 5 March 2026 | **Not in place.** This proof of concept uses the global endpoint, which is acceptable only because the data is synthetic |
| Contract and transfers | Not checked here | **DPO:** processing agreement, sub-processors, transfer mechanism |

## Risks
| Risk to people | Now | Measure | Left after it |
|---|---|---|---|
| Claimant's name, address or health details reach OpenAI | **High**: only five patterns are redacted | Better detection, handler guidance, EU project, zero retention | Medium |
| A wrong answer leads to a wrong claim decision | Medium | Quotes shown, person decides, missing-document check, sample reviews | Low to medium |
| Employees are monitored through usage data | Medium | Report shows totals only and withholds countries with fewer than 3 active users. The audit log itself still holds user ids | Low, if log access is restricted |
| Data is kept too long | **High**: no retention period is set | **DPO** sets periods for the log and the vector cache | Low |
| Restricted documents are exposed | Low | Two layers of access rules, tested | Low |

## Rights of individuals
- **Access and erasure:** questions can be found by user id. A claimant can only be found by searching the text.
- **Conflict to resolve:** erasing a log line breaks the hash chain that proves the log is intact. **DPO** and CISO must choose, for
  example a short retention period, or storing the text separately from the chained record.
- **Human review:** every claim decision is made by a person, so the assistant makes no automated decision (GDPR art. 22).

## Before real data
- [ ] DPO agrees the legal bases and the retention periods
- [ ] OpenAI contract, EU project and retention option in place
- [ ] Redaction tested on real, approved examples
- [ ] German works council consulted
- [ ] Employee notice and handler guidance published
- [ ] DPO opinion recorded and this document signed

Sources: [OpenAI data controls](https://developers.openai.com/api/docs/guides/your-data),
[OpenAI data residency](https://developers.openai.com/api/docs/guides/data-residency) (read in part)
