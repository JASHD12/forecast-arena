# AWS costs: what the stack costs per month and how it is kept low

Written 2026-12-04 at the owner's request. These are **estimates** from AWS price pages read on
that date (CloudFront always-free allowance, Bedrock Guardrails per-text-unit prices, the Ergo
model card) and from the size of this project; they are not a quote. Check Billing, Cost
Explorer and the Free Tier page before each paid step (AGENTS S1: the hard cap is US$10 a month).

## Expected cost per month (eu-north-1)

| Item | When it exists | Estimate per month |
|---|---|---|
| S3 buckets (site, state, batch, shadow) | always | under US$0.10 (tens of MB) |
| CloudFront mirror | always (T472) | US$0: always-free 1 TB out and 10 M requests per month |
| Lambda (shadow job about 2 min a day, Ask API) | with `enable_shadow` / `enable_ask_api` | US$0: far inside the free allowance |
| API Gateway HTTP API, DynamoDB on demand | Ask API only | about US$0 at 30 calls a day |
| ECR (one shadow image, older images expire) | with `enable_shadow` | about US$0.10 |
| CloudWatch logs (7 days), dashboard, alarms | Ask API only | about US$0 (verify the free dashboard and alarm counts on the pricing page) |
| Bedrock Guardrails (content and PII filters) | Ask API only | under US$0.50 at 30 calls a day (US$0.10 to 0.15 per 1,000 text units) |
| Ask API model calls | Ask API only | capped at US$3 by the meter; at 30 short calls a day about US$0.10 on a small model |
| Cost Explorer API (spend panel, T473; `aws-cost.yml`, T493) | optional | US$0.30 (one call a day at US$0.01) |
| Budgets with the deny-all action | always | US$0 (the first two budgets with actions are free; verify) |
| **Steady state, Ask API off** | | **about US$0.2 to 1** |
| **Steady state, Ask API on** | | **about US$1 to 4** |
| Ergo replay (`ergo-eval.yml`) | once | up to US$5 (token cap in the workflow; `--estimate` first) |
| Hard stop | always | at US$10 the budget action attaches a deny-all policy to the deploy and Bedrock roles |

The account is on the AWS free plan with US$120 credits until 3 June 2027, so the owner should pay
nothing out of pocket in that time if usage stays as above. After that date (or if the plan is
upgraded) the same table applies as real money. The budget alert filter should exclude credits so
that it shows real spend.

## What keeps it low (already in the code)

- **No load balancer, no NAT gateway, no Fargate service.** The container API (about US$16 a month
  for the ALB alone) stays off (`enable_container_api = false`); the Lambda API replaces it.
- **Everything optional is off by default:** Ask API, shadow job. Nothing is created until the
  owner flips the variable.
- **Pay per request** (DynamoDB on demand, HTTP API, Lambda), reserved concurrency 2 and API
  throttling, so a flood cannot run up a bill.
- **Meter in layers:** 30 model calls a day, US$3 a month, 300 output tokens, then the budget
  action at US$10.
- **Short retention:** logs 7 days (Ask API, shadow), shadow output 30 days, ECR keeps few images,
  old site versions expire after 7 days (this PR).
- **Cheapest CloudFront price class** (`PriceClass_100`: North America and Europe).
- **Models:** Ergo only in the offline replay with a token cap; the Ask API uses a small EU model.
- **GitHub keeps the heavy work:** the daily forecasts, ledger and site build run on GitHub Actions
  (free for a public repository); AWS only mirrors and serves.

## What to watch

1. Billing, Cost Explorer: look once a week for the first month.
2. Bedrock batch and Guardrails prices change; re-read the pages when a paid step starts.
3. Data transfer between regions is not free; the stack keeps everything in eu-north-1 and the EU
   inference profile only crosses EU regions.
4. When the free plan ends, upgrade deliberately or close the account; the stack is Terraform and
   can be destroyed with `terraform destroy` (bootstrap state bucket last).
