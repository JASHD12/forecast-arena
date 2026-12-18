# Target employers (owner fills in; no employer facts are added by the agent)

Since 2026-12-15 the target is **full-time ML / AI engineer roles in India and Germany** (owner
answer, DECISIONS). Track every application and referral in `docs/owner/applications.csv`; the agent
adds a row only from a job page it read that day. The CV drafts are `docs/owner/cv-ml-engineer-india.md`
and `docs/owner/cv-ml-engineer-germany.md`; the messages are in `docs/owner/referral-kit.md`.

Which result to lead with, by employer type:

| Employer type | Which result to lead with | 60-second pitch variant |
|---|---|---|
| Energy, utilities, trading, flexibility and tariff providers | the euro value of the day-ahead forecast (`value.html`) | "My forecasts are committed before the auction; planned on them, a home battery saves about X EUR a year, Y% of perfect foresight." (X and Y from `lab-decision-value-r1.json`) |
| Insurance, banking, credit | calibration, proper scores, pre-registration, audit trail (`methods.html`, `docs/explainers/`) | "Probabilities are scored in public with intervals; negative results are published." |
| E-commerce and marketplaces | experimentation and forecasting with intervals (`findings.html`) | "Paired day-block comparisons decide what is a real difference." |
| Any ML team | MLOps: gated promotion, CI, Terraform with keyless OIDC (`aws.html`) | "Every number on the site is computed from a ledger by code." |

Add real employers below, each with a one-line reason and the date you checked their job ad.
