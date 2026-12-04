# 20 · The AWS platform parts (T489 to T495)

What this is: six optional AWS parts that show training, serving, data engineering, orchestration and cost
control, **all on the project's own public data**. They take no input from visitors, so no data-protection
review is needed for them (the Ask API, which would, stays off). Every switch defaults to false. Nothing here
writes to the ledger or changes a live forecaster (I4, I8).

## The parts

| Part | Where | What it does |
|---|---|---|
| Retrain on Fargate Spot | `src/arena/lab/aws_retrain.py`, `infra/aws/retrain.tf` | Monthly arm64 spot task trains the LightGBM challenger and the champion on the same cut, scores both on 28 held-out days, writes `models/ml_power/<date>/`. Promotes nothing. |
| Our own model on Lambda | `apps/llm_lambda/`, `Dockerfile.llm_lambda`, `infra/aws/llm_lambda.tf` | The pinned Qwen2.5-1.5B Q4_K_M model in an arm64 container image; benchmark only, reserved concurrency 1, no public URL. |
| Data lake | `src/arena/analytics/lake.py`, `infra/aws/lake.tf` | Ledger tables as Parquet, Glue tables, an Athena workgroup with a 10 MiB scan limit and saved queries. |
| State machine | `infra/aws/state_machine.asl.json`, `pipeline.tf` | The shadow day with retries, a catch per step and a failure alarm. |
| Watchdog | `apps/watchdog/handler.py` | Hourly Lambda, metric `SiteAgeHours`, alarm after 30 hours. |
| Cost report | `src/arena/lab/aws_cost.py`, `aws-cost.yml` | One Cost Explorer request, cost per service, share of the US$10 cap. |

## Why it was built this way

- **Evaluation arms, not features.** Each one is pre-registered (`lab/prereg/aws-retrain-r1.md`,
  `serverless-llm-r1.md`) before any run, so the result cannot shape the question.
- **Cost bounded by construction.** Spot, scale-to-zero, reserved concurrency 1, a scan limit, a US$10 budget
  action. No NAT gateway, load balancer or always-on instance.
- **Numbers come from files.** The site's AWS page counts resources from the `.tf` files and reads cost from a
  committed result file (I5). The Lambda cost is billed GB-seconds at the x86 price, stated as an upper bound
  because the Arm rate did not render on the pricing page.
- **Same answer in two engines.** A test runs the Athena SQL files through DuckDB and compares rows with the
  site's own queries.

## What was rejected

SageMaker endpoints (hourly cost, GPU quota), a Fargate service behind a load balancer, anything visitor-facing
that sends typed input (needs a privacy review), and promoting the retrained model automatically (I8).

## Ten questions an interviewer may ask

1. **Why Fargate Spot for training?** A monthly job tolerates interruption and spot is cheaper; the task exists only while it runs. If interrupted, the next schedule retries; nothing depends on it.
2. **Does the retrain change the live model?** No. It writes a registry entry and a card. Promotion is a separate, versioned decision (I8).
3. **Why a Lambda container for the LLM, not SageMaker?** No idle cost and no GPU quota. The honest limit: a 1.5B model on CPU is slow; the benchmark measures how slow and what it costs.
4. **How do you know the cost number?** Lambda's REPORT line gives billed milliseconds and memory; the code multiplies by the price read from the pricing page. It is an upper bound, and says so.
5. **What if the model does not fit or time out?** The result is recorded as not runnable with the reason. Nothing is estimated (I5).
6. **Why Athena and DuckDB in the same repo?** DuckDB runs the tests offline; Athena runs the same SQL in the cloud. The parity test is the proof they agree.
7. **What does Step Functions add over a Lambda trigger?** Bounded retries, a catch on every task, a failure state with an alarm, and a diagram that is drawn from the definition itself.
8. **How is spend limited?** A budget action denies spend at US$10; reserved concurrency, a scan limit and spot cap each part; every switch is off until the owner enables it.
9. **Why no access keys?** GitHub OIDC assumes scoped roles; names are limited to `forecast-arena-*`, so a new part cannot reach other resources.
10. **What did you not verify?** Terraform is validated by CI but not applied here; the `ubuntu-24.04-arm` runner, Fargate Spot in the Scheduler, the Athena scan-limit minimum and arm64 container support were not confirmed from the docs and are listed in `docs/SOURCES.md` as assumptions to check on the first run.
