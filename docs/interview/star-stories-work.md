# STAR stories from my jobs (owner fills in; T553)

Experienced-hire loops ask about work, not side projects. The agent writes no facts here: every
`[FILL IN]` is yours, from memory and your own notes. Keep each story to about 90 seconds and have
one number in the result. Never share confidential details (customer names, internal system names,
non-public figures).

## 1. Paytm Money: idempotent orders (retries without duplicates)

- **Situation:** [FILL IN: what went wrong or could go wrong when a sell or switch order was retried]
- **Task:** [FILL IN: what you owned]
- **Action:** [FILL IN: the idempotency key, where it was stored (MySQL or Redis), how you tested it]
- **Result:** [FILL IN: the effect, for example duplicate orders after the change; your CV says the
  APIs handled 50K+ orders a month]
- **Likely follow-ups:** exactly-once against at-least-once; what happens when the key store is
  down; how long keys live.

## 2. Paytm Money: Kafka ingestion and validation

- **Situation:** [FILL IN: data quality problem across portfolio data]
- **Task / Action / Result:** [FILL IN]
- **Follow-ups:** ordering, replays, dead-letter queues, schema evolution, backfills.

## 3. Paytm Money: a production incident you investigated with AWS logs and metrics

- **Situation / Task / Action / Result:** [FILL IN]
- **Follow-ups:** how you found the cause, what you changed so it could not recur, what you alerted on.

## 4. MAQ Software: automating reporting with Databricks

- **Situation / Task / Action / Result:** [FILL IN; your CV says about 15 hours a week saved]

## 5. MAQ Software: the LangChain document assistant service

- **Situation / Task / Action / Result:** [FILL IN: how it was tested and deployed with GitHub Actions]
- **Link to this project:** how you evaluate an LLM feature now (`docs/interview/ml-system-design.md`, section 5).
