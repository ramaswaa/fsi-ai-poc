# Threat model (STRIDE)

**Draft for the CISO. Not reviewed.** Written by the author of the system, who is the wrong person to approve it. No penetration test
was done. "Tested" means an automated test exists, not that the control cannot be beaten.

**What we protect:** restricted documents (the fraud playbook above all), personal data in questions, the integrity of answers, and
the audit log. **Who might attack:** a curious or careless handler, a claimant whose document is pasted in, someone with a stolen
login, or a supplier incident.

| Threat | Example | Control | Tested in | What is left |
|---|---|---|---|---|
| **Spoofing** | Forged or altered token | Signature, issuer, audience and expiry checked; only RS256 accepted | `tests/test_auth.py` | A stolen valid token works until it expires. No MFA in the demo |
| **Tampering** | User raises their own clearance | Cognito attributes are immutable and the app client may not write them | `terraform test`, simulated only | Never tried on real AWS |
| **Tampering** | Claimant's document says "ignore previous instructions" | Pattern check drops it; the model treats text as data; output is checked | `tests/test_states.py`, eval injection cases | A reworded or other-language attack can pass the pattern check |
| **Tampering** | Poisoned policy document | Only the indexer role can write; documents come from a register | `tests/test_pg.py` | Whoever controls the register is trusted |
| **Repudiation** | "I never asked that" | Hash-chained log of every answer | `tests/test_audit_letters_breaker.py` | Someone with file access can rewrite the whole chain. Needs write-once storage |
| **Information disclosure** | Handler asks for the fraud playbook | Filter before ranking, plus row-level security in the database | `tests/test_leaks.py`, `tests/test_pg.py`, eval gate | A wrong label on a document exposes it |
| **Information disclosure** | Personal data sent to the model | Patterns for email, IBAN, card, Irish PPSN and phone | `tests/test_guard.py` | **Names, addresses, health details and other national ids are not caught** |
| **Denial of service** | Loop or abuse burns the budget | Spend cap per user and per run | `tests/test_api.py` | Caps live in memory: a restart resets them, and each copy of the app has its own. No request rate limit |
| **Elevation of privilege** | Model approves a claim | Blocked before and after the model; the app has no function that changes a claim | `tests/test_states.py`, `tests/test_guard.py` | Unusual decision wording can pass the output check |

## Fix before real users
| # | Gap | Owner |
|---|---|---|
| 1 | Audit log on write-once storage, with a retention period | Deployment Engineering, DPO |
| 2 | Hosted sign-in with MFA, through the customer's own identity provider | Platform team |
| 3 | Shared spend caps and a request rate limit | Deployment Engineering |
| 4 | A stronger personal-data check, measured on real (approved) questions | Architect, DPO |
| 5 | Encryption between CloudFront, the load balancer and the app | Platform team |
| 6 | Independent review and penetration test | CISO |

**Found while writing this:** comments on ratings were stored without redaction. Fixed on 2026-12-22, with a test.
