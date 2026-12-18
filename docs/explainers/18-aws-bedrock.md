# Explainer 18 · AWS, Amazon Bedrock and Amazon Ergo

Phase: Part 7 of the backlog (T460 to T474). Owner request 2026-12-03. PR 1 is offline code; nothing here is applied until the owner finishes H65 to H68.

## What was asked, and what was built

The owner wanted real cloud infrastructure, for its weight in hiring conversations: Amazon Bedrock with Amazon's new model Ergo, plus AWS components, all under US$10 a month. Built offline, tested without an account:

1. **A Bedrock adapter** (`arena.llm.bedrock_converse`): the same `LLMClient` as the Claude and OpenAI-compatible adapters, over the Converse API, with tool use, cache-token accounting, Guardrail config and a refusal path. Tested against botocore's Stubber, which checks every request against AWS's own service model.
2. **Keyless Terraform** (`infra/aws/bootstrap`): a GitHub OIDC provider and three roles (plan, deploy, bedrock) that trust only this repository's workflows, a state bucket, and a hard cost cap: a budget whose 100% action attaches a deny-all policy to the roles.
3. **Workflows**: `aws-plan` (read-only, on pull requests), `aws-apply` and `ergo-eval` (manual, in the GitHub environment `aws`). A test fails if an access key appears.
4. **An opt-in Ask API**: Lambda behind an HTTP API, the site's refusals first, a grounded-number check, a DynamoDB meter with a daily call and a monthly dollar limit, a Bedrock Guardrail. Off until the owner decides.
5. **A shadow comparison** (`arena health shadow-parity`) for a later re-run of the deterministic forecasters on another cloud.
6. **A pre-registered Ergo replay** (`lab/prereg/ergo-r1.md`): non-inferiority to the Claude forecaster and lower cost, only on batch days after Ergo's May 2026 cutoff.

## How the pieces fit

GitHub Actions asks GitHub for a short-lived OIDC token; AWS STS exchanges it for a role session if the token's repository and environment match the role's trust policy. The Lambda reads `chat/pack.json` from the site bucket, picks the best facts, calls Ergo through Bedrock behind a Guardrail, and returns the reworded answer only if every number is in the facts. The meter reserves the worst-case cost before the call and settles to the real cost after it.

## Why it is built this way

- **OIDC, not keys.** A stolen long-lived key is the classic cloud incident. A token that exists for minutes, bound to a repository and an environment, removes the thing to steal.
- **A kill switch in the account, not only in code.** Application limits can have bugs. The budget action denies everything at the IAM level.
- **Lambda, not an always-on service.** The container API with a load balancer costs about US$16 a month before a single request, over the cap. It stays in the Terraform, off.
- **Ergo as a lab arm first.** Every other model went through a pre-registered replay; a new vendor does not get a shortcut. The cutoff rule stops a model that has seen the answers from looking skilled.
- **No forecasts from the Ask API.** A forecast of record exists before its answer; a reworded fact does not break that.

## What was rejected

EC2 or Fargate for the API; stored AWS keys; self-hosting the 1.1-trillion-parameter weights; training on Ergo outputs (terms not read); calling a Bedrock prompt-routing feature (unsupported for Ergo, and the project routes on measured records, not model confidence).

## Honest limits

Terraform was not run in the session that wrote it (the permission system blocked a downloaded binary), so CI's `terraform validate` is the first real check. The shadow runner and Bedrock batch inference are not built (see DECISIONS for why). Ergo's reasoning-effort field in Converse is unconfirmed by the model card; the first live run is a three-question smoke test. Nothing has been measured against Ergo yet: no claim about its accuracy is made.

## Ten questions an interviewer may ask

1. **Why OIDC instead of access keys?** Short-lived, scoped to a repository and an environment, nothing to leak or rotate.
2. **How do you cap cost?** Layers: throttling, reserved concurrency, a conditional-update meter, max tokens, a budget action that attaches deny-all.
3. **Why not run the API on Fargate?** The load balancer alone exceeds the whole budget.
4. **What is a cross-region inference profile?** Bedrock routes the request to a Region with capacity; Ergo is served only through profiles, so IAM names the profile ARN.
5. **How do you stop the model inventing numbers?** Every number in the reply must appear in the facts or the question; otherwise the facts are returned instead.
6. **Why a leakage cutoff for a model you only evaluate?** Training data after the question date would let it recall the answer.
7. **What does Guardrails add if you already refuse in code?** A second, independent layer on input and output, enforced by the platform.
8. **How do you test AWS code without an account?** botocore's Stubber (validates against the service model), moto for DynamoDB and S3, plain fakes for the model.
9. **Why is the DynamoDB condition written as `<= :room`?** Conditions cannot do arithmetic, so the room left is computed in code; the update stays atomic.
10. **What would you do with a larger budget?** Run the shadow job and the mirror deploy, add batch inference for cheaper replays, and put the Ask API behind a custom domain with a WAF.
