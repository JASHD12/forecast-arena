# SOURCES.md - verified external facts

Every external fact the code relies on (API endpoints, parameters, publication times,
terms, licences, GitHub Action versions) is listed here with the official page it was
checked against and the date. Code must not rely on anything that is not in this table.

| Fact | Source URL | Date checked | Notes |
|---|---|---|---|
| `actions/checkout` current major is `v7` (latest v7.0.1) | https://github.com/actions/checkout (tags) | 2026-11-12 | read via `git ls-remote --tags` |
| `actions/setup-python` current major is `v7` (latest v7.1.0) | https://github.com/actions/setup-python (tags) | 2026-11-12 | same |
| `actions/configure-pages` `v6`, `actions/upload-pages-artifact` `v5`, `actions/deploy-pages` `v5` | https://github.com/actions (tags of each repo) | 2026-11-12 | for T030 |
| SMARD index `https://www.smard.de/app/chart_data/{filter}/{region}/index_{resolution}.json` returns `{"timestamps":[ms...]}`; chunk `.../{filter}_{region}_{resolution}_{ts}.json` returns `{"meta_data":{...},"series":[[ms, value or null]...]}` | https://github.com/bundesAPI/smard-api (openapi.yaml) and live calls | 2026-11-12 | no key needed |
| SMARD filter ids: 4169 price DE/LU, 410 load, 4359 residual load, 4067 wind onshore, 1225 wind offshore, 4068 solar | https://github.com/bundesAPI/smard-api (openapi.yaml) | 2026-11-12 | 4169 and 410 fetched live |
| SMARD chunks are weekly, start Monday 00:00 Europe/Berlin, hold 167/168/169 hourly values; future hours are `null` | live calls (weeks of 2026-03-23, 2026-10-19, 2026-11-09) | 2026-11-12 | fixtures in `tests/fixtures/smard/` |
| SMARD price history (4169, hour) starts 2018-10-01 Berlin | live index | 2026-11-12 | first timestamp 1538344800000 |
| SMARD hourly price = mean of the four 15-minute day-ahead prices (`quarterhour` resolution exists) | live comparison, week of 2026-11-02 | 2026-11-12 | e.g. 243.00 = mean(250.96, 245.99, 240.00, 235.05) |
| At 11:00 UTC on 2026-11-12 prices were published through 2026-11-12 only; delivery-day prices appear after the noon auction on D-1 | live call | 2026-11-12 | publication time to be logged daily (T023/T027) |
| SMARD data licence: CC BY 4.0, attribution "Bundesnetzagentur \| SMARD.de"; free use under § 111d EnWG. The page notes the licensing of wholesale prices is under review (HEDWIG procedure) | https://www.smard.de/home/datennutzung | 2026-11-12, re-read 2026-11-22 | same wording on 2026-11-22: CC BY 4.0, attribution "Bundesnetzagentur \| SMARD.de", wholesale-price licensing under review (HEDWIG); the forecast-audit example ships only derived binary events and probabilities, no price series |
| Bright Sky `GET https://api.brightsky.dev/weather` (`dwd_station_id`, `date`, `last_date` inclusive, `tz`, `units=dwd`) returns `{"weather":[...],"sources":[...]}`; no key; free for all purposes; DWD terms apply | https://api.brightsky.dev/openapi.json, https://brightsky.dev/docs/ | 2026-11-12 | live calls for 4 stations |
| Bright Sky `temperature` = air temperature at the timestamp (2 m); `precipitation` = total of the previous 60 minutes (mm); `fallback_source_ids` marks values from another station; source `observation_type` is `historical`/`current` (observations) or `forecast` (DWD MOSMIX) | https://api.brightsky.dev/openapi.json | 2026-11-12 | |
| Bright Sky `wind_gust_speed` = speed of the maximum wind gust during the previous hour, 10 m above ground; km/h with `units=dwd` (m/s with `si`). Present in observation and MOSMIX forecast records; Berlin-Dahlem 00403 has none (all null, checked 8 Aug-12 Nov 2026), the other three stations have them | https://api.brightsky.dev/openapi.json; live responses | 2026-11-12 | used by `gust_gt` |
| CoinGecko Demo API: root `https://api.coingecko.com/api/v3`, key header `x-cg-demo-api-key`, 100 calls/min, history limited to the past 365 days; keyless API (~5 calls/min, shared IP) is for testing only, "not suitable for ... scheduled polling" | https://docs.coingecko.com/demo/reference/authentication.md, https://docs.coingecko.com/docs/keyless-public-api.md, https://docs.coingecko.com/docs/common-errors-rate-limit.md | 2026-11-12 | 10,000 credits per month and 100 calls/min confirmed on the owner's dashboard 2026-11-22; about 40 calls a day are used; live from 2026-11-22 |
| CoinGecko `/coins/{id}/market_chart?vs_currency=usd&days=365&interval=daily` -> `{"prices": [[unix_ms, price]...]}`; daily points at 00:00 UTC; "the last completed UTC day (00:00) is available after 00:35 UTC the next day"; "values may be revised for up to 2 days" | https://docs.coingecko.com/demo/reference/coins-id-market-chart.md | 2026-11-12 | fixtures confirm 365 midnight points + one current-price point |
| CoinGecko attribution: when displaying price data, text such as "Data provided by CoinGecko" (or logo) with a hyperlink to coingecko.com | https://brand.coingecko.com/resources/attribution-guide | 2026-11-12 | shown in the site footer when crypto questions exist |
| CoinGecko API Terms of Service: NOT read by the agent (the page answers 403 to scripted requests; opening it in a headless browser was refused by the permission system) | https://www.coingecko.com/en/api_terms | 2026-11-12 | H12: the owner reads and confirms |
| GitHub Pages "Data collection": when a GitHub Pages site is visited, the visitor's IP address is logged and stored for security purposes, whether or not the visitor is signed in | https://github.com/github/docs/blob/main/content/pages/getting-started-with-github-pages/what-is-github-pages.md (docs source; docs.github.com not reachable from the agent's network) | 2026-11-12 | stated on the Privacy page |
| LightGBM 4.7.0 scikit-learn API: `LGBMRegressor(objective="quantile", alpha=<level>)` fits a quantile regressor; `deterministic=True` with `force_row_wise=True` and fixed `random_state` gives reproducible fits; `n_jobs`, `verbose=-1` accepted | https://lightgbm.readthedocs.io/en/stable/Parameters.html, https://lightgbm.readthedocs.io/en/stable/pythonapi/lightgbm.LGBMRegressor.html; checked by running the installed package (unit tests) | 2026-11-13 | T112 |
| Optuna 5.0.0: `create_study(direction="minimize", sampler=TPESampler(seed=...))`, `study.optimize(objective, n_trials=...)`, `trial.suggest_int/suggest_float(log=True)`, `study.best_params`; same seed gives the same best parameters (unit test) | https://optuna.readthedocs.io/en/stable/reference/generated/optuna.create_study.html | 2026-11-13 | T112 |
| SHAP 0.54.1: `shap.TreeExplainer(model).shap_values(X)` supports LightGBM models and returns one value per row and feature | https://shap.readthedocs.io/en/latest/generated/shap.TreeExplainer.html; checked by running (unit test) | 2026-11-13 | T112 |
| statsmodels 0.15.0: `ETSModel(y, error="add", trend=None, seasonal="add", seasonal_periods=7).fit(disp=False)`, `get_prediction(start, end)` gives `predicted_mean` and `var_pred_mean` (needs a pandas Series, a plain array fails in 0.15.0); `SARIMAX(y, order, seasonal_order, trend="c").fit(disp=False).get_forecast(h)` gives the same two fields | https://www.statsmodels.org/stable/generated/statsmodels.tsa.exponential_smoothing.ets.ETSModel.html, https://www.statsmodels.org/stable/generated/statsmodels.tsa.statespace.sarimax.SARIMAX.html; checked by running (unit tests) | 2026-11-13 | T114 |
| Chronos-Bolt tiny (`amazon/chronos-bolt-tiny`, 9M parameters, Apache-2.0, revision a0e552de83495b5c28c14c71c374f3e33280b340) via `chronos-forecasting` 2.3.2: `BaseChronosPipeline.from_pretrained(id, device_map="cpu", torch_dtype=...)`, `predict_quantiles(inputs, prediction_length, quantile_levels)` returns quantiles shaped [series, horizon, levels]; native levels 0.1..0.9. Weights download over plain HTTPS from huggingface.co and us.aws.cdn.hf.co with `HF_HUB_DISABLE_XET=1` | https://huggingface.co/amazon/chronos-bolt-tiny (model card), https://pypi.org/project/chronos-forecasting/2.3.2/ ; checked by running on CPU | 2026-11-13 | T114 |
| fastembed 0.9.1: `TextEmbedding(model_name="BAAI/bge-small-en-v1.5", cache_dir=...)` loads a local ONNX model (384 dimensions; it downloads the quantized export `Qdrant/bge-small-en-v1.5-onnx-Q`; both that repo and BAAI/bge-small-en-v1.5 are MIT-licensed per their Hub metadata) and `.embed(list_of_texts)` yields one numpy vector per text; weights download from huggingface.co once and are cached | https://qdrant.github.io/fastembed/ , https://pypi.org/project/fastembed/0.9.1/ , https://huggingface.co/BAAI/bge-small-en-v1.5 ; checked by running on CPU | 2026-11-13 | T120 |
| LangGraph 1.2.21 (MIT): `StateGraph(TypedDictState)`, `add_node(name, fn)`, `add_edge(START/name, name/END)`, `add_conditional_edges(source, path, path_map)` where `path` returns the next node name; `compile()` gives a runnable whose `invoke(state, {"recursion_limit": n})` runs the graph and returns the final state; exceptions raised in a node propagate out of `invoke`. docs.langchain.com is not reachable from this environment, so this was read from the PyPI page and the installed package's own docstrings and signatures (`inspect.signature`), then checked by running the unit tests | https://pypi.org/project/langgraph/1.2.21/ ; installed package docstrings | 2026-11-13 | T121 |
| llama-cpp-python 0.3.36 (MIT; source distribution only, builds with CMake; `CMAKE_ARGS=-DGGML_NATIVE=OFF` for a portable build): `Llama(model_path, n_ctx, seed, n_threads, verbose)`; `create_chat_completion(messages, max_tokens, temperature, seed, response_format={"type": "json_object", "schema": ...}, stream=True)` yields chunks with `choices[0].delta.content` and `finish_reason`; `create_chat_completion` has no `stopping_criteria` parameter in this version (only `create_completion` does), so the deadline is checked between streamed chunks; `tokenize(bytes, add_bos)` | https://pypi.org/project/llama-cpp-python/0.3.36/ ; installed signatures (`inspect.signature`); checked by a real CPU run (about 20 s per question on 4 cores) | 2026-11-13 | T122 |
| Qwen2.5-1.5B-Instruct GGUF, file `qwen2.5-1.5b-instruct-q4_k_m.gguf` (1.12 GB), official repo `Qwen/Qwen2.5-1.5B-Instruct-GGUF`, revision 91cad51170dc346986eccefdc2dd33a9da36ead9, licence apache-2.0, not gated (no terms to accept) | https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF (Hub API metadata) | 2026-11-13 | T122 |
| Claude Haiku 5.5 (`claude-haiku-5-5`) list price: $0.10 per 1M input tokens and $0.50 per 1M output tokens for prompts up to 100K tokens ($0.50 / $2.50 beyond); thinking tokens are billed as output | Anthropic's Claude API reference bundled with Claude Code (model table cached 2026-11-03); the live pricing page was not fetched from this environment | 2026-11-13 | T123 |
| Apache Airflow 3.4.0 (Apache-2.0) with apache-airflow-providers-standard 1.21.0: `from airflow.sdk import DAG` (`schedule`, `start_date`, `catchup`, `dagrun_timeout`, `default_args`, `tags`, `doc_md`), `from airflow.providers.standard.operators.bash import BashOperator`, `from airflow.models.dagbag import DagBag` (`dag_folder`; `.dags`, `.import_errors`); a DAG's `schedule` is the cron string and `topological_sort()` gives task order. Install with the official constraints file `constraints-3.4.0/constraints-<python>.txt` | https://pypi.org/project/apache-airflow/3.4.0/ ; https://raw.githubusercontent.com/apache/airflow/constraints-3.4.0/constraints-3.12.txt ; installed signatures checked by running | 2026-11-13 | T153 |
| helm/kind-action: current major v1 (latest tag v1.15.2; inputs include `cluster_name`, `version` default v0.33.0, `kubectl_version`); kind latest v0.33.0. `kind load docker-image <img> --name <cluster>` loads a local image | `git ls-remote --tags` of github.com/helm/kind-action and github.com/kubernetes-sigs/kind; action.yml at tag v1.15.2 | 2026-11-13 | T151 |
| MCP Python SDK `mcp` 2.3.0 (MIT): `from mcp.server import MCPServer`; `MCPServer(name, instructions=...)`; `@server.tool(annotations=ToolAnnotations(read_only_hint=True, ...))` builds the schema from type hints; `server.run("stdio")`; client `mcp.Client(server_or_StdioServerParameters)` as an async context manager with `list_tools()` / `call_tool(name, args)` returning `CallToolResult` (`structured_content`, `is_error`); `StdioServerParameters(command, args, env)` | https://pypi.org/project/mcp/2.3.0/ (README) and the installed package's signatures and docstrings; checked by in-process and stdio tests | 2026-11-13 | T125 |
| DuckDB 1.5.6: `SET enable_external_access = false` blocks file and network access (for example `read_csv` on a local path fails), and `SET lock_configuration = true` stops later `SET` statements | checked by running against the installed DuckDB (unit test `test_sql_is_read_only`); the docs site was not fetched from this environment | 2026-11-13 | T125 |
| Bright Sky data come from opendata.dwd.de: historical CDC hourly observations, current-day POI reports, MOSMIX local forecasts | https://api.brightsky.dev/openapi.json (description) | 2026-11-12 | historical obs of 11 Nov were published by 11:00 UTC on 12 Nov |
| DWD open data (spatial data and HVD) may be re-used under CC BY 4.0 with the source acknowledged | https://www.dwd.de/EN/service/legal_notice/legal_notice.html | 2026-11-12 | attribution used: "Deutscher Wetterdienst (DWD), via Bright Sky" |
| Stations (DWD id): Frankfurt/Main 01420, Berlin-Dahlem (FU) 00403, Hamburg-Fuhlsbüttel 01975, München-Flughafen 01262; each has hourly observations since 2010/2011 and a MOSMIX forecast point | https://api.brightsky.dev/sources?dwd_station_id=... | 2026-11-12 | München-Stadt 03379 has no MOSMIX point; Berlin-Tempelhof has a 2022 gap |
| Open-Meteo free API: non-commercial only, < 10,000 calls/day, 5,000/hour, 600/minute, per IP; data CC BY 4.0 | https://open-meteo.com/en/terms | 2026-11-12 | from this sandbox the shared IP had already exhausted the daily quota (HTTP 429) |
| Wikimedia top list `https://wikimedia.org/api/rest_v1/metrics/pageviews/top/{project}/all-access/{YYYY}/{MM}/{DD}` returns up to 1000 articles (`article`, `views`, `rank`); 404 before publication | live calls | 2026-11-12 | de list of 11 Nov had 997 entries; lists of 11 Nov were published by 11:30 UTC on 12 Nov |
| Wikimedia per-article `.../per-article/{project}/all-access/user/{title}/daily/{YYYYMMDD}/{YYYYMMDD}`; title percent-encoded incl. `/` (`AC%2FDC`); 404 when no data | live calls | 2026-11-12 | |
| Wikimedia API rate limits (new in 2026): 200 req/min for unauthenticated clients with a compliant User-Agent (contact URL or e-mail), 10 req/min unidentified; at most 3 concurrent requests; honour Retry-After on 429/503 | https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits | 2026-11-12 | 429 with `retry-after: 2..11` seen from this shared sandbox IP |
| Scripts must send an informative User-Agent with contact information | https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy | 2026-11-12 | ours: `ForecastArena/0.1 (+<repo URL>; <ARENA_CONTACT or repo URL>)` |
| Wikidata `https://www.wikidata.org/w/api.php?action=wbgetentities&sites=dewiki&titles=a|b&props=claims|sitelinks` gives P31; human = Q5; missing titles are flagged `missing` | live call | 2026-11-12 | up to 50 titles per call |
| Licence of pageview statistics: **not verified** (the API documentation page renders with JavaScript only) | https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/ | 2026-11-12 | site attribution names the source without claiming a licence; re-check |
| ECB Data Portal `https://data-api.ecb.europa.eu/service/data/EXR/D.USD+JPY.EUR.SP00.A?format=csvdata&startPeriod=...&detail=dataonly` returns CSV (`TIME_PERIOD`, `OBS_VALUE`, ...); no key | live calls | 2026-11-12 | fixing of 11 Nov had Last-Modified 14:57 UTC |
| Reference rates are updated around 16:00 CET on working days except TARGET closing days; concertation around 14:10 CET; four decimals | https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html | 2026-11-12 | |
| TARGET closing days = 1 Jan, Good Friday, Easter Monday, 1 May, 25 and 26 Dec: matches every weekday of the EUR/USD series 2019-01-01 to 2026-11-11 (0 mismatches) | the data above | 2026-11-12 | the TARGET calendar page is a PDF |
| ECB website terms: free use; the ECB must be cited as source; modifications (e.g. computed growth rates) must be stated | https://www.ecb.europa.eu/home/disclaimer/html/index.en.html | 2026-11-12 | site says "log returns computed by Forecast Arena" |
| Anthropic Messages API via the official Python SDK `anthropic` 2.8.0 (`client.messages.create(model, max_tokens, system, messages, tools)`); content blocks `text`/`thinking`/`tool_use`; `tool_result` blocks with `tool_use_id`, `is_error`; `stop_reason` end_turn/max_tokens/stop_sequence/tool_use/pause_turn/refusal; `usage.input_tokens/output_tokens`; current models reject `temperature`/`top_p`/`top_k` (400 on API version 2026-10-21); forced `tool_choice` any/tool rejected on the newest models | claude-api skill reference (cached 2026-11-03) and the installed SDK | 2026-11-12 | SDK 2.8.0 sends `anthropic-version: 2026-10-21` and the key as `Authorization: Bearer` (observed with a mock transport) |
| OpenAI chat completions: `POST {base}/chat/completions`; `max_completion_tokens` (`max_tokens` deprecated); `temperature` 0-2; function tools `{type: function, function: {name, description, parameters}}`; tool messages need `tool_call_id`; response `choices[0].message.tool_calls[].function.arguments` is a JSON string; `finish_reason` stop/length/content_filter/tool_calls; `usage.prompt_tokens/completion_tokens` | https://github.com/openai/openai-openapi (openapi.json) | 2026-11-12 | |
| German nationwide public holidays (New Year, Good Friday, Easter Monday, 1 May, Ascension, Whit Monday, 3 Oct, 25/26 Dec) used as a model feature | statutory list; **not checked against an online page** in this session | 2026-11-12 | feature only; affects no question or resolution |
| GDELT terms: all datasets free for unlimited, unrestricted use; any use or redistribution must cite the GDELT Project and link https://www.gdeltproject.org/ | https://gdeltproject.org/about.html#termsofuse | 2026-11-12 | |
| GDELT DOC 2.0 API `https://api.gdeltproject.org/api/v2/doc/doc` (`query`, `mode=artlist`, `format=rss` (RSS only in ArtList mode), `sort=datedesc`, `maxrecords` up to 250, `startdatetime`/`enddatetime` YYYYMMDDHHMMSS); limit: one request every 5 seconds | https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/ and the API's own 429 message | 2026-11-12 | from this sandbox's shared IP: one 200 (empty result), then 429s and connection resets |
| Wikipedia REST `https://{lang}.wikipedia.org/api/rest_v1/page/summary/{title}` returns `title`, `description`, `extract` (lead) | live calls | 2026-11-12 | same Wikimedia rate limits as above; only the URL is stored in traces |
| `actions/setup-node` current major is `v7` (v7.1.0); axe-core 4.14.0 is the latest stable npm release | https://github.com/actions/setup-node (tags), `npm view axe-core` | 2026-11-12 | T074 a11y job |
| `actions/cache` major `v6`, `actions/upload-artifact` major `v7` | https://github.com/actions/cache, https://github.com/actions/upload-artifact (tags) | 2026-11-12 | weekly workflow |
| MLflow 3.18: the plain file store is in maintenance mode and raises unless `MLFLOW_ALLOW_FILE_STORE=true`; a SQLite file (`sqlite:///...`) works with `mlflow-skinny` + SQLAlchemy + Alembic | the installed package's own error message and a test run | 2026-11-12 | |
| Evidently 0.7.23: `Report([DataDriftPreset()]).run(current, reference)`, `.save_html()`, `.dict()["metrics"]`; needs pandas < 3; telemetry via `iterative-telemetry` is used by its UI/collector and is disabled by `DO_NOT_TRACK` | the installed package source and a test run | 2026-11-12 | weekly drift report |
| `astral-sh/setup-uv` latest is v10.3.3 but moving major tags stop at `v7` | https://github.com/astral-sh/setup-uv (tags) | 2026-11-12 | not used: CI installs with pip from the lock file |
| Structured outputs: `output_config.format = {"type": "json_schema", "schema": ...}` on `messages.create`; the first text block is valid JSON for the schema; `output_config` also carries `effort` | Claude API skill docs (python/claude-api/tool-use.md, Structured Outputs) | 2026-11-13 | T190; applied only to calls without tools |
| Automatic prompt caching: top-level `cache_control={"type": "ephemeral"}`; usage fields `cache_read_input_tokens`, `cache_creation_input_tokens`; minimum cacheable prefix 512 tokens on Claude Haiku 5.5; cache reads 0.1x and 5-minute writes 1.25x the input price on models other than Opus 5.5/Sonnet 5.5/Fable/Mythos | Claude API skill docs (shared/prompt-caching.md) | 2026-11-13 | T190; multipliers in `site/llm_obs.py` |
| OTLP/JSON encoding: lowerCamelCase keys, `traceId` (16 bytes) and `spanId` (8 bytes) as hex strings, enums as integers, 64-bit integers and `*UnixNano` timestamps as decimal strings; `TracesData` > `resourceSpans` > `scopeSpans` > `spans`; POST to `/v1/traces` with `Content-Type: application/json` | https://github.com/open-telemetry/opentelemetry-proto (docs/specification.md, opentelemetry/proto/trace/v1/trace.proto) | 2026-11-13 | T191; opentelemetry.io is not reachable from the agent sandbox |
| OpenTelemetry GenAI client spans: span name `{gen_ai.operation.name} {gen_ai.request.model}`, kind CLIENT, `gen_ai.provider.name`, `gen_ai.usage.input_tokens` includes cached tokens, `gen_ai.usage.cache_read.input_tokens`, `gen_ai.response.finish_reasons`, `error.type` | https://github.com/open-telemetry/semantic-conventions-genai (docs/gen-ai/client-inference.md) | 2026-11-13 | T191; status Development; the conventions moved out of semantic-conventions |
| Polars 2.1.0 (+ `polars-runtime-32` 2.1.0) installs next to pandas 2.3.3 and pyarrow; `pl.scan_parquet(...).join(...).group_by(...).agg(...).collect()` | https://pypi.org/project/polars/ ; installed and run in this repository's notebook | 2026-11-14 | T191; `requirements/nb.txt` |

## Availability rules for historical data

Conservative rules for when a value counts as "available" to a forecaster (SPEC 7.0).
Filled in per source by T023, T040, T042, T044.

- **SMARD day-ahead price** for delivery day D: available from 14:00 Europe/Berlin on D-1
  (publication is around 13:00; one hour of margin). `arena.sources.smard.price_available_at`.
- **SMARD actuals** (load, generation) for Berlin day D: available two days after D ends.
  `arena.sources.smard.actuals_available_at`.
- **DWD hourly observations** (Bright Sky): available 6 hours after their timestamp.
  `arena.sources.brightsky.observation_available_at`.
- **DWD MOSMIX forecasts**: no history is available through Bright Sky; the morning job
  snapshots the forecast it saw (`snapshots/weather/`), and only snapshots are used later.
- **Wikimedia pageviews** of UTC day X: available from X+2 00:00 UTC (lists were seen
  published by midday of X+1). `arena.sources.wikimedia.pageviews_available_at`.
- **ECB fixing** of day X: available from 17:00 Europe/Berlin on X (published ~16:00 CET).
  `arena.sources.ecb.fixing_available_at`.


## 2026-11-15 Audit repair verification

- Anthropic Python SDK documents automatic retries and the per-request
  `client.with_options(max_retries=0)` override:
  https://github.com/anthropics/anthropic-sdk-python#retries . Production requests disable
  hidden retries so each guarded attempt consumes an observable request allowance (T193d).
- Chat Completions returns prompt/completion token usage on the completion object:
  https://developers.openai.com/api/reference/resources/chat . The compatible adapter retains
  these reported fields on content-filter refusals and distinguishes absent usage from zero.
- GitHub workflow-run completion events fire regardless of workflow conclusion; the observer
  executes CI-approved stable code, never artifacts from a triggering run:
  https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#workflow_run .
- GitHub REST exposes individual run attempts and per-attempt jobs/steps, allowing failed
  attempts to remain visible after a successful rerun:
  https://docs.github.com/en/rest/actions/workflow-runs#get-a-workflow-run-attempt and
  https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt .
- GitHub CLI supports `gh api --paginate --slurp` to collect complete JSON pages:
  https://cli.github.com/manual/gh_api . Incomplete or inaccessible evidence blocks readiness.

## 2026-11-19 SMARD licence and forecast series (T222a)

| Fact | Source | Checked |
|---|---|---|
| SMARD data (market data section and download centre) is CC BY 4.0; attribution "Bundesnetzagentur \| SMARD.de". The page says legal questions on licensing wholesale prices are under review (HEDWIG procedure); no restriction is stated. The page has no last-updated date | https://www.smard.de/home/datennutzung | 2026-11-19 |
| Forecast series ids: 3791 forecast generation offshore, 123 onshore, 125 photovoltaics, 715 other, 5097 wind and PV, 122 total. There is no forecast-load id in the spec | https://raw.githubusercontent.com/bundesAPI/smard-api/main/openapi.yaml | 2026-11-19 |
| Series 125 (hour, DE): latest weekly chunk (week of 2026-11-16 Berlin) had values up to 2026-11-19 22:00 UTC, `meta_data.created` 2026-11-18 17:06 UTC, still unchanged at 16:06 UTC on 2026-11-19; the remaining hours of the chunk were null. So D+1 forecasts had not appeared by 16:06 UTC on D | live call, one observation | 2026-11-19 |

| Series 125 again: on 2026-11-19 at about 19:26 UTC the latest chunk had values up to 2026-11-20 22:00 UTC and `meta_data.created` 2026-11-19 17:16:53 UTC, i.e. the forecasts for 2026-11-20 were published at about 17:16 UTC on the 19th (2026-11-18: 17:06 UTC). Both after the 09:30 UTC lock | live call, second observation | 2026-11-19 |

## Experiments lab: fine-tuning stack (checked 2026-11-21)

- Qwen2.5-1.5B-Instruct and Qwen2.5-0.5B-Instruct: licence `apache-2.0` (model card metadata via the Hugging Face API); revisions
  pinned in the notebook: 1.5B `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`, 0.5B `7ae557604adf67be50417f59c2c2f167def9a775`
  (both last modified 2024-09-25, so their data predates every lab window). `YES` and `NO` are single tokens in the Qwen tokenizer
  (ids 14004 and 8996, checked 2026-11-21).
- peft 0.22.0 (Apache-2.0): `LoraConfig`, `get_peft_model`, `prepare_model_for_kbit_training` signatures read from the installed package.
- transformers 5.22.2: `BitsAndBytesConfig` arguments `load_in_4bit`, `bnb_4bit_quant_type`, `bnb_4bit_use_double_quant`,
  `bnb_4bit_compute_dtype`; `Qwen2ForCausalLM.forward(..., logits_to_keep=...)`; `get_cosine_schedule_with_warmup`.
- bitsandbytes 0.50.2 (MIT): installed only inside the Colab notebook (needs a CUDA GPU).
- llama.cpp `convert_hf_to_gguf.py` and `llama-quantize`: the notebook clones the current default branch and records the commit in
  `run_summary.json` (not pinned, because a verified tag could not be looked up from the build sandbox).

## Experiments lab: what companies use (lab sources, seen 2026-11-21 through web search; most pages not read in full)

Used for the one-line "why companies use it" on the Lab page. Confidence: V = primary source seen, S = secondary write-up.

- RAG with hybrid retrieval and reranking: SAP, Siemens and Bosch Werkstudent postings ask for RAG (V, e.g.
  https://jobs.sap.com/job/Walldorf-Working-Student-%28fmd%29-Generative-AI-Engineer-69190/1281420901); hybrid search with
  Reciprocal Rank Fusion and a cross-encoder is the usual described pattern (S,
  https://towardsdatascience.com/hybrid-search-and-re-ranking-in-production-rag).
- Fine-tuning (LoRA/QLoRA, distillation): Uber Michelangelo supports full fine-tuning and LoRA/QLoRA (S,
  https://www.uber.com/blog/open-source-and-in-house-how-uber-optimizes-llm-training/); Netflix post-training with SFT, DPO and
  distillation (S, https://noise.getoto.net/2026/02/13/scaling-llm-post-training-at-netflix/); Amplify 2025 AI engineering survey:
  41% fine-tune, about 40% of those with LoRA/QLoRA (S, https://www.notion.com/lp/ai-engineering-survey).
- LLM evaluation and LLM-as-judge: Airbnb on evaluation noise (V,
  https://airbnb.tech/ai-ml/from-weeks-to-a-day-how-we-made-llm-evaluation-fast-enough-to-iterate-on/); Zalando LLM-judge for search
  quality (S, https://engineering.zalando.com/posts/2026/03/search-quality-assurance-with-llm-judge.html); Anthropic guidance on
  rubrics (V, https://platform.claude.com/docs/en/build-with-claude/define-success).
- Shadow deployment and safe rollout: Uber (V, https://www.uber.com/blog/raising-the-bar-on-ml-model-deployment-safety/).
- Gateways, routing and MCP: Uber GenAI Gateway and MCP Gateway (V, https://www.uber.com/blog/genai-gateway/,
  https://www.uber.com/blog/designing-mcp-gateway/).
- Probabilistic and global forecasting: Zalando inventory optimisation with LightGBM global models (S,
  https://engineering.zalando.com/posts/2025/06/inventory-optimisation-system.html).
- Retrieval models used by the lab (checked with the installed fastembed 0.9.1): `BAAI/bge-small-en-v1.5` (dense, MIT) and the
  cross-encoder `Xenova/ms-marco-MiniLM-L-6-v2` (apache-2.0, 0.08 GB).

## ONNX export and runtime (T277), checked 2026-11-21
- `skl2onnx` 1.20.0: conversion of `HistGradientBoostingRegressor(loss="quantile")` fails when building the `TreeEnsembleRegressor` node (tested locally); `onnxmltools` 1.16.0 `convert_lightgbm` works for LightGBM quantile regressors (max difference 1.1e-6 against LightGBM). Licences: onnxmltools Apache-2.0, onnx Apache-2.0, onnxruntime 1.31.1 MIT (package metadata).

## Chronos-2 (T259/T275b), checked 2026-11-21
- `amazon/chronos-2` on the Hugging Face Hub: licence Apache-2.0 (model card metadata), revision `29ec3766d36d6f73f0696f85560a422f50e8498c`, loaded with `chronos-forecasting` 2.3.2 (`Chronos2Pipeline`, input shape series x variates x history, `predict_quantiles` returns a list of tensors). CPU inference of one 28-value series took about 3 s on first call.

## Qdrant (T291), checked 2026-11-22
- `qdrant-client` 1.20.0 (PyPI metadata: Apache-2.0, Python >= 3.10); server image `qdrant/qdrant:v1.20.2` exists on Docker Hub (tag list read 2026-11-22), Apache-2.0. Local mode (`QdrantClient(":memory:")` or a path) needs no server; `query_points` with a `Filter` of `FieldCondition`/`Range` is the filtered search used for the forecast-time rule.

## Observability stack (T295), checked 2026-11-22
- `prometheus-client` 0.26.0 (PyPI: Apache-2.0 and BSD-2-Clause, Python >= 3.9). Server images `prom/prometheus:v3.16.0` and `jaegertracing/all-in-one:1.76.0` exist on Docker Hub (tag lists read 2026-11-22); both Apache-2.0. Jaeger accepts OTLP over HTTP on port 4318 (`/v1/traces`, JSON) and serves traces at `/api/traces?service=...` on port 16686.

## TypeScript (T296), checked 2026-11-22
- `typescript` 7.0.2 on npm (Apache-2.0, `npm view`); `module: "none"` is no longer accepted by this version, so the config uses `es2020` for a file without imports or exports, which compiles to a plain script. Installed only in `tools/site-ts` (dev dependency, lock file committed); the site itself loads the compiled `app.js` and ships no TypeScript.

## AWS as code and S3 tests (T292), checked 2026-11-22
- `boto3` 1.44.9 and `moto` 5.2.5 (PyPI, Apache-2.0); botocore needs `python-dateutil<3`, so they live in their own requirements file and CI environment (like dbt). Terraform image `hashicorp/terraform:1.17.2` exists on Docker Hub (the CLI is under the Business Source License; running `fmt` and `validate` in CI is within its terms). The AWS provider is constrained to `>= 6.0, < 7.0`; its registry page could not be read from the agent environment (the registry host is blocked), so `terraform validate` in CI is the check of the resource arguments.
- The MinIO image is no longer on Docker Hub (repository not found, 2026-11-22), so the S3 tests use moto's S3 implementation instead of a MinIO container.

## DWD terms for new topics (T302), read 2026-11-22 from the sandbox
- `https://opendata.dwd.de/README.txt`: free of charge, access without registration, the terms of use are the DWD legal notice; DWD stores IP addresses for at most 7 days.
- `https://www.dwd.de/EN/service/legal_notice/legal_notice_node.html`: content of dwd.de is re-usable "solely under the terms of the Creative Commons license BY 4.0 providing the source is duly acknowledged"; all open spatial data and high-value datasets likewise. Attribution wording already used on the site: "Deutscher Wetterdienst (DWD)". (The owner declined a pollen topic on 2026-11-22; the DWD terms are kept as the reference for any later DWD data.)
- Not read (host blocked in this environment, 2026-11-22): umweltbundesamt.de and luftqualitaet.api.bund.dev (air quality), autobahn.api.bund.dev, ec.europa.eu (Eurostat), bundesbank.de. No licence is assumed for any of them.

## In-browser model for Ask the Arena tier 2 (T316), read 2026-11-23
- npm registry `@mlc-ai/web-llm`: latest 0.2.89 (2026-11-17); pinned 0.2.87 (published 2026-10-30), licence Apache-2.0. `lib/index.js` is a single ESM file with no imports; SHA-256 `3bff4c55cd2f0200711517341babcebe7a91a8ef85b983420439fcf26835a674` (from the registry tarball; the code refuses to load the jsDelivr copy if its hash differs). The jsDelivr host itself was not reachable from this environment, so that the CDN serves identical bytes is unverified.
- Model: `mlc-ai/Qwen2.5-0.5B-Instruct-q4f16_1-MLC` on Hugging Face (17 files, about 290 MB, last modified 2025-09-07, commit 32ff081f…); base model `Qwen/Qwen2.5-0.5B-Instruct`, licence Apache-2.0 (Hugging Face API). Weight files redirect to `*.hf.co`; the runtime wasm comes from `raw.githubusercontent.com/mlc-ai/binary-mlc-llm-libs` (WebLLM's `modelLibURLPrefix`, version `v0_2_87`). In 0.2.87 the entry lists `vram_required_MB` 944.62.
- API used: `CreateMLCEngine(modelId, {initProgressCallback})` and `engine.chat.completions.create({messages, temperature, max_tokens})` (typings read from the package's `engine.d.ts`).

## Claude list prices for the second judge model (T328), read 2026-11-23
- `https://platform.claude.com/docs/en/about-claude/pricing`: Claude Sonnet 5.5 $2 per million input tokens and $10 per million output tokens (prompts up to 100,000 tokens); Claude Haiku 5.5 $0.10 and $0.50; Claude Opus 5.5 $4 and $20. Used by `price_for` in `src/arena/site/llm_obs.py`.

## A2A (agent-to-agent) protocol and the official Python SDK (T360), read 2026-11-26
- PyPI `a2a-sdk` **1.3.1** (released 2026-11-17), licence **Apache-2.0**, Python >= 3.10; the README of `github.com/a2aproject/a2a-python` says it "implements the A2A Protocol Specification 1.0, with compatibility mode for 0.3". Pinned in `requirements/a2a.txt` with the `http-server` extra only (Starlette, sse-starlette); `uv pip check` against the project environment passes (protobuf 7.36.2, pydantic 2.13.5, httpx 0.28.1 stay at the existing pins).
- **Not reachable from this environment (`ENOTFOUND`, 2026-11-26):** `a2a-protocol.org`, so the written specification pages were **not read**. Every fact below comes from the installed SDK's source and its generated protobuf types (`a2a/types/a2a_pb2.py`), which are the Python surface of the specification; anything the SDK does not show is marked unverified.
- Verified in the SDK source (read and run locally on 2026-11-26):
  - Agent Card (`a2a_pb2.AgentCard`): `name`, `description`, `supported_interfaces` (each `AgentInterface`: `url`, `protocol_binding`, `tenant`, `protocol_version`), `provider`, `version`, `documentation_url`, `capabilities` (`streaming`, `push_notifications`, `extensions`, `extended_agent_card`), `security_schemes`, `security_requirements`, `default_input_modes`, `default_output_modes`, `skills` (`AgentSkill`: `id`, `name`, `description`, `tags`, `examples`, `input_modes`, `output_modes`), `signatures`, `icon_url`. Served at the well-known path `/.well-known/agent-card.json` (`AGENT_CARD_WELL_KNOWN_PATH`) with an ETag.
  - Transports in the SDK: JSON-RPC over HTTP (`create_jsonrpc_routes`), REST (`create_rest_routes`), gRPC (extra not installed); the client factory resolves the card, picks the best interface and returns a `Client` whose `send_message(SendMessageRequest)` yields `StreamResponse` objects (`task`, `message`, `status_update`, `artifact_update`).
  - Task states (`TaskState`): `SUBMITTED`, `WORKING`, `COMPLETED`, `FAILED`, `CANCELED`, `INPUT_REQUIRED`, `REJECTED`, `AUTH_REQUIRED` (prefix `TASK_STATE_`); roles `ROLE_USER`, `ROLE_AGENT`. A `Part` carries one of `text`, `raw`, `url` or `data` (a JSON value) plus `media_type`; an `Artifact` has `artifact_id`, `name`, `parts`.
  - Server side: an `AgentExecutor` implements `execute(context, event_queue)` and `cancel(...)`; the executor must enqueue a `Task` before any status update (the SDK raises `InvalidAgentResponseError: Agent should enqueue Task before TaskStatusUpdateEvent event` otherwise); `TaskUpdater` publishes `start_work`, `add_artifact`, `complete`, `failed`; `DefaultRequestHandlerV2(agent_executor, task_store, agent_card)` with `InMemoryTaskStore`.
  - **In-process transport:** the SDK has no special one, but the Starlette routes run behind `httpx.ASGITransport`, and `ClientFactory(ClientConfig(httpx_client=...)).create_from_url(...)` accepts that client, so a full card fetch plus `message/send` round trip needs no socket (checked with a scratch script: card 200, task `TASK_STATE_COMPLETED`, one data artifact).
  - Authentication schemes are declared in `security_schemes` / `security_requirements`; this project declares none (localhost and in-process only).
- Unverified (no specification access): the normative wording of the specification, its method-name list beyond what the SDK implements, and any extension registry. Nothing in the code relies on them.

## Crypto sentiment: GDELT tone, Reddit terms, sentiment model (T370), read 2026-11-27

| Fact | Source | Checked | Note |
|---|---|---|---|
| GDELT DOC 2.0 `mode=TimelineTone` returns the average tone of all matching coverage per time step (tone binned from -100 extremely negative to +100 extremely positive; real values are typically within about -10..+10); `mode=TimelineVolRaw` returns the actual number of distinct matching articles (plus a `norm` field) instead of a percent of all coverage; `format=json` or `csv`; `startdatetime`/`enddatetime` (YYYYMMDDHHMMSS) or `timespan` (`15min`, `h`, `d`, `w`, `m`; default 3 months); more than a week of range gives daily steps; operators `sourcelang:english`, `domain:`; limit: one request every 5 seconds | https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/ | 2026-11-27 | live call from this sandbox returned 429/empty (shared IP); the response layout is therefore taken from recorded fixtures only once one is obtained (T371), not from memory |
| Reddit Data API Terms (read in full for sections 2.8, 2.9, 3.1, 3.2, 4.2): access only with the OAuth credentials and an unmasked User-Agent; limits at Reddit's sole discretion; **3.2 forbids using User Content to train a machine learning or AI model without the rightsholders' permission, retaining User Content beyond the approved use case (delete what is not needed), and any revenue from the API**; 3.1 says research in excess of rate limits or any use not expressly permitted needs a separate agreement; 4.2 attribution as the Developer Documentation describes; on termination all stored content and "data or models derived from User Content" must be deleted | https://www.redditinc.com/policies/data-api-terms | 2026-11-27 | the Developer Documentation (rate limits, User-Agent format, OAuth) is `https://www.reddit.com/wiki/api/`, which served only a JavaScript challenge page to this fetcher, so rate limits are **not verified**; nothing about Reddit is coded from memory |
| Model for sentiment: `mrm8488/distilroberta-finetuned-financial-news-sentiment-analysis`, licence **Apache-2.0**, 82M parameters (DistilRoBERTa, fine-tuned on Financial PhraseBank, accuracy 0.98 on its own eval set), labels `0` negative, `1` neutral, `2` positive, `RobertaForSequenceClassification`, revision `ae0eab9ad336d7d548e0efe394b07c04bcaf6e91`, `model.safetensors` 328,499,560 bytes, LFS sha256 `c0b61385e4482edd179b69042c014dcb53a79431784f34a0171f5d43b092feaa` | https://huggingface.co/mrm8488/distilroberta-finetuned-financial-news-sentiment-analysis (API, raw `config.json`, `README.md`, `resolve` header `x-linked-etag`) | 2026-11-27 | trained on formal English news sentences, not on crypto slang; the card is auto-generated |
| `ProsusAI/finbert` is licensed CC-BY-NC-SA-4.0 (non-commercial, share-alike): **rejected** as the sentiment model; `ElKulako/cryptobert` is MIT and `cardiffnlp/twitter-roberta-base-sentiment-latest` is CC-BY-4.0 (kept as alternatives) | https://huggingface.co/api/models/ProsusAI/finbert and the other model pages (`cardData.license`) | 2026-11-27 | |

## X (Twitter) API terms and prices, read 2026-11-27 (not used)

| Fact | Source | Checked | Note |
|---|---|---|---|
| X API is **pay-per-use** with credits bought in the Developer Console; reads cost per resource returned (Posts $0.005, Users $0.010, Likes $0.001); writes per request; pay-per-use is capped at 3 million Post reads per monthly billing cycle; no free read tier is described on the page (new payers can earn free credits) | https://docs.x.com/x-api/getting-started/pricing | 2026-11-27 | 1,000 Posts a day would be about US$5 a day (about US$150 a month) at the listed price; needs an X developer account and a payment card (S2, no spending) |
| Developer Agreement III.A(k) and the API Restricted Use Rules: "X prohibits any use of the X APIs and/or X Content to fine-tune or train a foundation or frontier model with the exception of Grok" | https://docs.x.com/developer-terms/agreement and https://docs.x.com/developer-terms/restricted-use-cases | 2026-11-27 | a small logistic model on aggregate scores is not a foundation model, but the clause shows how restrictive the terms are; a lawyer's reading is not available here |
| Content compliance: stored X Content must be kept up to date and deleted or modified when deleted or modified on X (within 24 hours of a request) | https://docs.x.com/developer-terms/policy | 2026-11-27 | an archive of daily aggregates derived from Posts is a grey area; storing Post text is not compatible with S7/S12 |
| Redistribution: only Post IDs and User IDs may be shared (up to 1,500,000 Post IDs to one entity per 30 days; unlimited for non-commercial academic research on behalf of an institution); content stays under the Developer Agreement; "Measuring the X service" (aggregate metrics, Posts per day, spam) is restricted | https://docs.x.com/developer-terms/restricted-use-cases and the Developer Policy | 2026-11-27 | the public site could show aggregate sentiment, not Posts |
| Recent search `GET /2/tweets/search/recent`: 450 requests per 15 minutes per app, 100 results max per request; full-archive search is a separate endpoint | https://docs.x.com/x-api/fundamentals/rate-limits | 2026-11-27 | no history without paying for full-archive; not read: the Display Requirements page and the Platform Usage Guidelines |

## EU AI Act texts read for the compliance note (T392), 2026-11-27

| Fact | Source | Checked | Note |
|---|---|---|---|
| Article 50(1): providers shall ensure AI systems meant to interact directly with natural persons inform them they are interacting with an AI system; 50(2): providers of AI systems generating synthetic audio, image, video or text content shall ensure the outputs are marked in a machine-readable format and detectable as artificially generated | https://artificialintelligenceact.eu/article/50/ | 2026-11-27 | the site is an unofficial mirror of Regulation (EU) 2024/1689; the official text is on EUR-Lex; application dates not checked |
| Annex III lists the high-risk areas, among them biometrics, critical infrastructure (AI systems intended as safety components in the management and operation of critical digital infrastructure, road traffic, or the supply of water, gas, heating or electricity), education, employment and worker management, and access to essential services including credit scoring | https://artificialintelligenceact.eu/annex/3/ | 2026-11-27 | the compliance note is the author's reading, not legal advice |

## Image input of the Claude API (T409), read 2026-11-28

| Fact | Source | Checked | Note |
|---|---|---|---|
| The Messages API accepts `image` content blocks (JPEG, PNG, GIF first frame only, WebP) as base64, URL or Files API sources, and `document` blocks (PDF, plain text). The content-block list has no audio and no video type | https://platform.claude.com/docs/en/build-with-claude/vision and https://platform.claude.com/docs/en/api/messages | 2026-11-28 | read with WebFetch; audio and video are therefore not built (DECISIONS, proposals) |
| Limits: 8000x8000 px and 10 MB (base64) per image; 600 images per request (100 on 200k-context models); above 20 images a stricter per-image size applies, so the code sends at most 20 images of at most 3000 px | same vision page, "Request limits" | 2026-11-28 | |
| Cost: `ceil(width/28) x ceil(height/28)` visual tokens per image, capped at 4,784 tokens and a 2,576 px long edge on Claude 4.7 and later (1,568 and 1,568 on older models); an 800x450 chart is 29x17 = 493 tokens; images go before the text in a message | same page, "Resolution and token cost" | 2026-11-28 | the budget guard estimates with the high-resolution cap |
| Claude does not read image metadata; uploaded images are kept under the API retention rules and not used for training | same page, FAQ | 2026-11-28 | charts contain no personal data (S12) |
| DWD radar composites on `opendata.dwd.de/weather/radar/composite/` (products dmax, hg, hx, hymecng, pg, rs, rv, vii, wn): a file about every 5 minutes, `rv` as `.tar` (about 1.3 MB), `hx` as `-hd5` (about 0.65 MB); no PNG or JPEG found in `rv` or `hx`; about 1.5 to 2 days of files listed, no stated retention | https://opendata.dwd.de/weather/radar/composite/ | 2026-11-28 | listings only; used in `docs/lab/vision-sources-feasibility.md`, no code relies on it |
| DWD legal notice: freely accessible geodata (including meteorological information with a location reference) may be reused under CC BY 4.0 with a source note; availability of opendata.dwd.de is not guaranteed; attribution template page not read | https://www.dwd.de/DE/service/rechtliche_hinweise/rechtliche_hinweise.html | 2026-11-28 | whether radar composites count is the owner's call (H54) |

## vLLM serving benchmark (T424, read 2026-12-01)

- vLLM 0.34.0, licence Apache-2.0 (PyPI metadata `license_expression`), Python 3.11 to 3.14. https://pypi.org/project/vllm/0.34.0/ (2026-12-01).
- x86 CPU backend: pre-built wheels since vLLM 0.17.0 for CPUs with avx512f (recommended) or avx2 (limited features); the wheel is a GitHub release asset (`vllm-<version>+cpu-cp38-abi3-manylinux_2_34_x86_64.whl`), installed with `--extra-index-url https://download.pytorch.org/whl/cpu`; Intel OpenMP and TCMalloc (`libtcmalloc-minimal4`) are put in `LD_PRELOAD`; `VLLM_CPU_KVCACHE_SPACE` sets the KV cache in GiB; supported data types FP32, FP16, BF16 with BF16 recommended; quantisation listed: AWQ, GPTQ, INT8 W8A8. LoRA is not mentioned. https://docs.vllm.ai/en/latest/getting_started/installation/cpu/ (page footer 2026-11-17, "latest developer preview docs"; read 2026-12-01).
- The OpenAI-compatible server (`vllm serve`, endpoints `/v1/chat/completions`, `/v1/models`, `/health`, `/metrics`): https://docs.vllm.ai/en/latest/serving/online_serving/ (footer 2026-11-26; read 2026-12-01). The flags `--dtype`, `--port`, `--max-model-len` and `--revision` were not stated on the pages read; the benchmark workflow prints the server's help for them before it runs (first run confirms).
- Wheel location, found 2026-12-01 after the docs' GitHub-release URL pattern returned HTTP 404 in the first workflow run (run 46488842416, `Install vLLM` step): the per-version package index https://wheels.vllm.ai/0.34.0/cpu lists `vllm-0.34.0+cpu-cp38-abi3-manylinux_2_39_x86_64.whl` (also aarch64 and macOS arm64 builds); it needs glibc 2.39 (ubuntu-latest is 24.04). Installed with `--extra-index-url https://wheels.vllm.ai/0.34.0/cpu` and `vllm==0.34.0+cpu`.
- Base model for the benchmark: `Qwen/Qwen2.5-1.5B-Instruct`, licence apache-2.0, revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306` (as above).
- Benchmark run, 2026-11-30 (GitHub-hosted `ubuntu-latest`, AMD EPYC 7763, 4 vCPUs, no GPU): workflow run 46493845766 on branch `claude/pages-update` (the first two attempts, 46488842416 and 46489548556, failed at the wheel install (HTTP 404) and at starting `vllm` (not on PATH), before any vLLM measurement). The help of `vllm serve` printed in the run lists `--dtype {auto,bfloat16,float,float16,float32,half}`, `--port`, `--max-model-len` and `--revision`.


## Own trained LLM (`llm_own`, T440), read 2026-12-03

- **Base model: `Qwen/Qwen3.5-4B`** (official Qwen repository, https://huggingface.co/Qwen/Qwen3.5-4B). Page metadata and API record: licence `apache-2.0`, not gated, not private, API sha `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a` (last modified 2026-03-02), `LICENSE` file is the standard Apache License 2.0 ("Copyright 2026 Alibaba Cloud"; https://huggingface.co/Qwen/Qwen3.5-4B/resolve/main/LICENSE); no usage restrictions beyond the licence on the card. Architecture `Qwen3_5ForConditionalGeneration` (model type `qwen3_5`; text part `qwen3_5_text`, 32 layers, hidden size 2560, vocabulary 248,320, hybrid attention: three linear-attention layers then one full-attention layer, 8 full-attention layers; a vision tower is present; tied embeddings); 4B parameters in the card (4,659,865,088 safetensors parameters including the vision part, BF16); context 262,144; thinking mode on by default, switched off with `enable_thinking: False` in the chat template arguments. **Step 0 result: licence verified (Apache-2.0).**
- **GGUF:** Qwen publishes no GGUF repository for it (the Qwen `-GGUF` URL answered HTTP 401, the model card links none). Community and organisation builds exist with `license:apache-2.0` tags: `ggml-org/Qwen3.5-4B-GGUF` (created 2026-11-12, the llama.cpp organisation's own conversions), `unsloth/Qwen3.5-4B-GGUF`, `bartowski/Qwen_Qwen3.5-4B-GGUF`, `lmstudio-community/Qwen3.5-4B-GGUF`. The plan's "official GGUF" requirement is read as: a GGUF from `ggml-org` or our own conversion with llama.cpp from the pinned Hub revision (the fine-tuned model must be converted by us anyway).
- **llama.cpp and llama-cpp-python:** the llama.cpp README shows Qwen3.5 in its quick start (`ggml-org/Qwen3.5-0.8B-GGUF`); `llama-cpp-python` changelog lists "Handle Qwen 3.5 hybrid prefix reuse" under 0.3.17; the project pins 0.3.36 (latest on PyPI 2026-12-03: 0.3.38). Not confirmed from sources: the upstream llama.cpp PR that added the architecture; the first benchmark run (T441/S0) confirms by loading a Q4_K_M file with the pinned wheel.
- **Risk to measure, not assume:** hybrid linear attention needs fast kernels for training (HF `transformers` support for `qwen3_5` and the fla/flash-linear-attention kernels); free T4 GPUs have no bfloat16, so the notebooks must run fp16 or load in 4-bit; both are checked in the notebooks' first cell before training starts.
- **Anthropic terms on training with Claude outputs (read from the live pages, 2026-12-03):**
  - Usage Policy, https://www.anthropic.com/legal/aup, "Effective Nov 12, 2026", under "Do Not Abuse Our Platform": the prohibited conduct list includes "Use outputs to train an AI model (e.g., “model scraping” or “model distillation”)" followed by "without prior authorization from Anthropic".
  - Commercial Terms of Service, https://www.anthropic.com/legal/commercial-terms, "Effective Jun 17, 2025", section D.4 (Use Restrictions): "Customer may not and must not attempt to (a) access the Services to build a competing product or service," "including to train competing AI models or resell the Services except as expressly approved by Anthropic;". Section B: "Customer ... owns its Outputs." Section D.2 incorporates the Usage Policy. No training exception or training-specific permission is described on either page.
  - Not read: the Service Specific Terms, PDF versions and version history.

## Open-model teacher for `llm_own` (T449), read 2026-12-03
- **Qwen3.5-9B** (`Qwen/Qwen3.5-9B`, official Qwen organisation, https://huggingface.co/Qwen/Qwen3.5-9B): card metadata `license: apache-2.0`; the LICENSE file is the standard Apache License 2.0 text ("Copyright 2026 Alibaba Cloud"), no extra clause and nothing on using outputs to train other models. HEAD revision `c202236235762e1c871ad0ccb60c8ee5ba337b9a` (Hugging Face API, `lastModified` 2026-03-02, `createdAt` 2026-02-27). The card states **no knowledge cutoff**; the citation gives February 2026. Thinking mode is on by default and is switched off with `enable_thinking=False` in the chat template (the `/nothink` soft switch is not supported). Loading: `AutoModelForMultimodalLM` (architecture `Qwen3_5ForConditionalGeneration`); the card says Qwen3.5 needs a recent transformers.
- **Closed-model terms read the same day (not used):** OpenAI Business Terms bar using Output "to develop any artificial intelligence models that compete with our products and services" and the Usage Policies (effective 2026-11-20) bar using OpenAI models or outputs to prepare training material for models "intended as alternatives to or substitutes for OpenAI models or services" (https://openai.com/api/policies/terms/, https://openai.com/policies/usage-policies/). Gemini API Additional Terms (archived 2025-11-20 version; the live page was not read): "You may not use the Services to develop models that compete with the Services" (https://ai.google.dev/gemini-api/terms-archive/terms_11_20_25).
- **gpt-oss-20b** (OpenAI, Apache-2.0 weights, about 16 GB in MXFP4, https://openai.com/index/introducing-gpt-oss/): not used, because it is unclear whether the 2026-11-20 OpenAI usage policy on "OpenAI models or outputs" reaches the open weights.

## Amazon Bedrock and Amazon Ergo (T460-T474), read 2026-12-03

- **Amazon Ergo-1.0**, Bedrock model card https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-ergo-1-0.html and the announcement https://www.aboutamazon.com/amazon-ergo (2026-12-01, Amazon Frontier Model Research): open-weight mixture-of-experts transformer, 1.1T total and 55B active parameters, text in and out, context 1M tokens, max output 128K, knowledge cutoff **May 2026**, launched 2026-12-01. Model ids `amazon.ergo-1.0`, `us.amazon.ergo-1.0`, `global.amazon.ergo-1.0`; "In-Region inference is not supported", so only the geo and global inference profiles work. APIs on `bedrock-runtime`: Responses, Chat Completions (OpenAI-compatible at `https://bedrock-runtime.<region>.amazonaws.com/openai/v1`), Converse, InvokeModel; streaming, prompt caching, batch inference, Guardrails and invocation logs supported; Knowledge Bases and intelligent prompt routing not.
- **Price** (on-demand, per 1M tokens): global profile US$1.00 input, US$3.00 output, US$0.03 cache read, US$1.25 cache write; US geo profile US$1.10, US$3.30, US$0.033, US$1.375. Flex and Batch listed at the same rates. No free tier mentioned. The price rows in `arena.site.llm_obs.PRICES` come from here.
- **Open weights:** Hugging Face `Amazon-FMR/Ergo`. **No licence name appears on either page** (the Bedrock card's licence field reads "your existing AWS Agreement, including AWS Service Terms", which covers the service, not the download). Whether Ergo outputs may be used to train other models is **not stated**; until read from the AWS Service Terms it is treated as not allowed.
- **Converse API** (https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html and the linked ToolConfiguration, ToolResultBlock, ToolUseBlock and TokenUsage pages): `converse(modelId, messages, system, inferenceConfig{maxTokens,temperature}, toolConfig{tools[].toolSpec{name,description,inputSchema{json}}}, outputConfig{effort}, guardrailConfig)`; message content blocks `text`, `toolUse{toolUseId,name,input}`, `toolResult{toolUseId,content,status}`; reply `output.message.content`, `stopReason` (`end_turn`, `tool_use`, `max_tokens`, `guardrail_intervened`, `content_filtered`, ...), `usage{inputTokens,outputTokens,cacheReadInputTokens,cacheWriteInputTokens}`; errors surface in boto3 as `ClientError` with the code (for example `ThrottlingException`, `ValidationException`). The reasoning effort of Ergo in Converse is not stated on the model card (it shows `reasoning_effort` for Chat Completions); the adapter uses the generic `outputConfig.effort` (low to max), which botocore's own service model accepts, and the first live run must confirm it.
- **GitHub Actions** (release pages, 2026-12-03): `aws-actions/configure-aws-credentials` v6.3.2 (major 6; OIDC quick start with `permissions: id-token: write`, `role-to-assume`, `aws-region`); `hashicorp/setup-terraform` v4.0.1.
- **Not yet verified (open before the first paid step):** the input format of Bedrock batch inference for Ergo (T466); Bedrock Guardrails prices; whether the Ergo global profile is served in the region chosen for the Ask API.

## Bedrock batch inference data format (T466a)
- Read 2026-12-04, AWS user guide "Format and upload your batch inference data" (docs.aws.amazon.com/bedrock/latest/userguide/batch-inference-data.html) and the `CreateModelInvocationJob` API reference: each input line is `{"recordId": ..., "modelInput": {...}}`; for the default job type `InvokeModel` the `modelInput` is the model's own body, for the type `Converse` it is a Converse request body; output lines hold `recordId`, `modelInput`, `modelOutput` or an `error`. Job fields used: `jobName`, `modelId`, `roleArn`, `modelInvocationType`, `inputDataConfig.s3InputDataConfig.s3Uri`, `outputDataConfig.s3OutputDataConfig.s3Uri`.
- Not verified: that Amazon Ergo-1.0 accepts Converse-type batch jobs, the minimum records per job and the 11-character recordId limit as a current quota. The first real job (T466b) decides; no result is assumed.

## LangSmith OpenTelemetry ingest (T476)
- Read 2026-12-04: docs.langchain.com/langsmith/trace-with-opentelemetry, /regions-faq and /cloud. OTLP over HTTP works without the LangChain SDK (the non-LangChain example uses the standard `OTLPSpanExporter` of `opentelemetry.exporter.otlp.proto.http`). Base URL is the API URL (`LANGSMITH_ENDPOINT`) plus `/otel`, exporters append `/v1/traces`: US `https://api.smith.langchain.com/otel`, EU `https://eu.api.smith.langchain.com/otel` (GCP europe-west4; the region is chosen when the account and key are created, no migration between regions; "We do not have a legal entity in the EU for customer contracting today"). Key in `x-api-key`; project in `Langsmith-Project` (documented as the legacy way; the newer way is `Langsmith-Agent-Id` and `Langsmith-Agent-Environment`, and mixing both returns 400). `gen_ai.*` attributes are mapped (`gen_ai.system`, `gen_ai.request.model`, `gen_ai.usage.input_tokens` and `output_tokens`, `gen_ai.input.messages`); the run type comes from `langsmith.span.kind`. Rate limit for `POST /otel/v1/traces` is 2000 per 10 (unit as printed on the page) per key. **Not stated:** whether OTLP/JSON is accepted, free-tier trace quota, retention.

## LiteRT-LM and Qwen4-35B-A3B (T487), read 2026-12-04
- https://huggingface.co/litert-community/Qwen4-35B-A3B : Apache-2.0; one file `qwen4-35b-a3b.litertlm`; text and image input; context 256K default, up to 1M. Minimums: Mac 36 GB+, Linux/Windows GPU 24 GB+ VRAM, CPU-only 32 GB+ RAM. File size, quantisation and speeds not stated. NVIDIA path is TensorRT-RTX (`--backend=npu`).
- https://huggingface.co/blog/litert-community/qwen4-in-litertlm (dated 2026-12-04): `litert-lm serve` exposes OpenAI-compatible `/v1/chat/completions` at `http://localhost:9379/v1`, model `qwen4-35b-a3b`; no benchmark numbers.
- https://github.com/google-ai-edge/LiteRT-LM : Apache-2.0, v0.20.0 (last release supporting Python 3.10); CLI `litert-lm` (`run`, `serve`, `import`).
- https://developers.google.com/edge/litert-lm/python : `pip install litert-lm-api`, `import litert_lm`, `Engine(path, backend=Backend.CPU()|GPU())`, `create_conversation`, `send_message`. No seed, sampling or JSON/grammar option documented; Linux GPU API and headless use not stated.
- https://docs.nvidia.com/deeplearning/tensorrt-rtx/latest/installing-tensorrt-rtx/prerequisites.html : RTX 2000 to 5000-series and DGX/RTX Spark listed; T4, L4, A100 not listed.
- https://research.google.com/colaboratory/faq.html : no GPU model or RAM per tier stated ("standard" vs "high memory" profile); pricing table did not render.

## Serving engines (T478), read 2026-12-04
- SGLang (Apache-2.0), https://docs.sglang.io/advanced_features/server_arguments.html : `python -m sglang.launch_server`; `--model-path`, `--host` (default 127.0.0.1), `--port` (30000), `--context-length`, `--dtype` (auto, half, float16, bfloat16, float, float32), `--device` (cuda, xpu, hpu, npu, cpu; auto-detected by default). Health path and OpenAI base path not stated on the pages read: the harness uses `/v1/models`. Install page targets Linux with NVIDIA GPUs; CPU setup unverified.
- llama.cpp server (MIT), https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md : `llama-server -m FILE --host --port -c N -np N`; continuous batching (`-cb`) and `--cache-prompt` on by default; `GET /health`; OpenAI-compatible under `/v1`.
- TensorRT-LLM (Apache-2.0; some bundled cubins under the NVIDIA Software License), https://nvidia.github.io/TensorRT-LLM/commands/trtllm-serve/trtllm-serve.html : `trtllm-serve <model> --host --port`; `/health`; OpenAI-compatible under `/v1`. Supported hardware (https://nvidia.github.io/TensorRT-LLM/supported-hardware.html): Blackwell, Hopper, Ada (L20, L40/L40S), Ampere (A100). **T4 and L4 are not listed; CPU is not mentioned.**
- vLLM (Apache-2.0), https://docs.vllm.ai/en/latest/cli/serve.html : `--dtype`, `--port` (8000), `--max-model-len`, `--revision`; latest release v0.34.0 on the GitHub releases page. Health path not stated in the pages read; the measured r1 run used `/health`.
- Not confirmed from the pages read: SGLang and vLLM health paths, SGLang's OpenAI base path, TensorRT-LLM OS support and version. LiteRT-LM facts are in the section above.

## Claude Haiku 5.5 on Amazon Bedrock (T465b)

Read 2026-12-04 (AWS Bedrock model card "Claude Haiku 5.5", launch date October 7, 2026, knowledge cutoff June 2026; the pages `models-supported.html` and `model-ids.html` are now redirect stubs to "models at a glance"):
- Base model ID `anthropic.claude-haiku-5-5`; geo inference profile IDs `us.`, `ca.`, `eu.`, `au.`, `jp.` plus `global.anthropic.claude-haiku-5-5`.
- `eu.anthropic.claude-haiku-5-5` can be called from `eu-north-1` (Stockholm is a listed source Region) and routes to eu-central-1, eu-north-1, eu-south-1, eu-south-2, eu-west-1 and eu-west-3. In-Region invocation (no profile) is **not supported** in eu-north-1.
- Converse API, client-side tool use and explicit prompt caching (min 512 tokens per checkpoint, 5 minutes or 1 hour) are supported. The page does not say anything about enabling model access or a use-case form; whether this account may use it is not known until a call is made.
- Not read: the Bedrock price for this model (the code uses the Anthropic list price as an assumption, flagged in `arena.site.llm_obs.PRICES`).
- 2026-12-04 llama.cpp install: the install guide (`docs/install.md`) lists conda-forge, Homebrew, Nix and Winget; it does not name the Linux release archives, and the release page's asset list could not be read, so `serve-bench.yml` uses `brew install llama.cpp` and the job log records `llama-server --version`. Latest release seen: v1.1.1 (4 Dec).

## AWS retrain on Fargate Spot (T491), read 2026-12-04
- Fargate pricing page (aws.amazon.com/fargate/pricing): "Fargate Spot for Amazon ECS is currently only available for Linux Operating System and x86 /ARM CPU Architecture", up to 70 percent below regular Fargate. The per-region price tables did not render for the fetcher, so **no Spot or Stockholm price is recorded here**. The cost per run is computed on the day of the run from the pricing page or the Price List API and written into the result (prereg H-AR2), never typed from memory.
- EventBridge Scheduler API reference: `EcsParameters` accepts a `CapacityProviderStrategy` (0 to 6 items). The reference does not say in words that `FARGATE_SPOT` is allowed; the user-guide page did not load. ASSUMPTION, checked by the first `aws-plan`/apply and by the first run.
- GitHub arm64 runner `ubuntu-24.04-arm` (used by `retrain-image.yml`): the runners page read does not mention arm64 or its billing for public repositories. ASSUMPTION; if the label is unavailable the owner changes `runs-on` or builds with QEMU.


## AWS data lake (T492), read 2026-12-04
- The Athena SQL files use only constructs that DuckDB and Athena (Trino) both accept (`GROUP BY` on named columns, `JOIN ... USING`, `power`, `least`, `greatest`, `round`); a unit test runs them in DuckDB against the site's own queries. Athena itself is not run here.
- ASSUMPTION, not read from the docs: the Athena workgroup setting `bytes_scanned_cutoff_per_query = 10485760` (10 MiB) is at or above the service minimum. If the first apply rejects it, raise it to the minimum the error names. Athena and Glue prices were not read; the data is a few kilobytes, so the cost is expected to be pennies and is recorded after the first query.

## AWS Lambda limits and price (read 2026-12-04, T495)
- docs.aws.amazon.com/lambda/latest/dg/gettingstarted-limits.html: memory 128 to 10,240 MB; timeout 1,800 s; container image up to 10 GB uncompressed; ephemeral /tmp 512 to 10,240 MB; "At 1,769 MB, a function has the equivalent of one vCPU"; default concurrency 1,000 per Region.
- aws.amazon.com/lambda/pricing: x86 "$0.0000166667 per GB-s" and "$0.20 per 1 million requests" (examples, us-east-1); free tier 1 million requests and 400,000 GB-seconds a month. The Arm Event-function rate did not render in the page text, so `lambda_bench.PRICE_GB_S_X86` is an upper bound.
- ASSUMPTION, checked on the first deploy: arm64 for container images was not stated on the limits page (it appears only for other Lambda products); the `public.ecr.aws/lambda/python:3.12-arm64` tag and `architectures = ["arm64"]` are used from general knowledge and the apply or build will fail loudly if wrong.

## Lambda memory limit of this account (observed 2026-12-05, T495)
`CreateFunction` with 4,096 MB was refused: "'MemorySize' value failed to satisfy constraint: Member must have value less than or equal to 3008". The limits page lists 10,240 MB; this account is capped at 3,008 MB until a Service Quotas increase (an owner action, optional). The variable default is 3,008.

## Lambda concurrency of this account (observed 2026-12-05, T495)
`PutFunctionConcurrency` with 1 was refused: it "decreases account's UnreservedConcurrentExecution below its minimum value of [10]". The account quota is therefore 10, and no function can reserve concurrency until a Service Quotas raise. `lambda_reserved_concurrency` defaults to -1 (none) for the watchdog and the serverless model. The opt-in Ask API (off) still sets `reserved_concurrent_executions = 2` and would hit the same refusal if enabled.

## 2026-12-05 · OpenAI cookbook "agent improvement loop"
https://developers.openai.com/cookbook/examples/agents_sdk/agent_improvement_loop, read 2026-12-05. A one-pass notebook: Agents SDK traces as JSONL, hardcoded or LLM feedback, LLM-written evals graded by Promptfoo (string assertions plus an LLM rubric at threshold 0.8) on the saved outputs, a HALO diagnosis report, and a handoff document for a human or Codex. No candidate is re-run and no code accepts or rejects a change; the same five traces feed feedback, evals and the gate. Used as the starting point for the handover `docs/project/handoff/agent-improvement-loop.md` (nothing built yet).

## 2026-12-05 · OpenAI Cookbook index
https://developers.openai.com/cookbook and its index https://developers.openai.com/cookbook/llms.txt, read 2026-12-05: 61 entries (12 articles, 49 examples), grouped as agents and tools, memory and context, evals and observability, guardrails and budgets, prompting, multimodal, audio, open-weight models, Codex, platform. No entry covers Brier scoring, classical ML baselines or static sites. Used for the handover `docs/project/handoff/openai-cookbook-adoption.md`; each page it names must be read again before its item is built.
Source ids used in lab results from this index: `openai-cookbook-cost-quality` ("Optimizing Customer Support Agents for Cost and Quality"), `openai-cookbook-macro-evals` ("Macro Evals for Agentic Systems"), `openai-cookbook-harness-evals` ("Harness-aware evaluation of plugins"). Only the index summaries were read; the pages are read before anything beyond the idea is taken from them.

## 2026-12-06 · Decision value of the power forecast (T506 to T512)
| Fact | Source URL | Date checked | Notes |
|---|---|---|---|
| The 15-minute market time unit went live in the European day-ahead coupling (SDAC) for trading day 2025-09-30, delivery day 2025-10-01 | https://www.epexspot.com/en/news/successful-implementation-15-minute-market-time-unit-mtu-sdac | 2026-12-06 | web search result summary of the EPEX SPOT release; the go-live date moved once (planned 2025-06-11) |
| SDAC day-ahead gate closure is 12:00 CET/CEST (production); the 14:00 time in member-test documents belongs to the test phase | https://support.nordpoolgroup.com/support/solutions/articles/8000121859-about-sdac-15-minute-member-test and the EPEX release above | 2026-12-06 | read from a search summary, not the full page; not re-checked for later changes. The code does not depend on it: it uses only the conservative `price_available_at` (14:00 Berlin on D-1), already above |
| SMARD hourly price = mean of the four 15-minute prices (so the hourly series stays valid after 2025-10-01) | row of 2026-11-12 above; consecutive cached chunk rows after 2025-10-01 are still 3 600 000 ms apart | 2026-12-06 | measured on `data_cache/smard/4169` |
| Prices for delivery day D are known after the auction on D-1 (about 13:00 Berlin), which is after our lock (B 09:30 UTC with B = D-1). At lock only day B's profile (known on B-1) is available | `price_available_at` in `src/arena/sources/smard.py`; SPEC 7.1 | 2026-12-06 | this is why the profile model may use day B's prices and nothing of day D |
| Dynamic electricity tariffs: BNetzA states suppliers need not offer one to every customer (freedom of contract) and a smart meter system is needed; the obligation to offer them is in EnWG § 41a (text and thresholds changed over versions, so the page makes no statement about thresholds) | https://bundesnetzagentur.de/DE/Vportal/Energie/Vertragsarten/DynStromtarife/start.html and https://www.gesetze-im-internet.de/enwg_2005/__41a.html | 2026-12-06 | context line only; the official text itself was not fetched here |

## 2026-12-06 · Karpathy repositories (T513 to T522)
Read 2026-12-06 from the repositories' own README pages (github.com/karpathy: micrograd, nn-zero-to-hero, minbpe, nanoGPT, llm.c, nanochat, autoresearch). No commit SHA is pinned because no code was copied: the transformer, the Muon optimiser (the published Newton-Schulz algorithm), the tokenizer study and the loop are our own implementations, so no licence file is vendored. If code is ever copied, keep the MIT notice, add `third_party/licenses/karpathy-<repo>.txt` and name the commit in the file header.
| Fact | Source | Notes |
|---|---|---|
| All seven repositories state the MIT licence (autoresearch only in its README, no LICENSE file) | each repository's README | ideas are cited, not copied |
| minbpe warns that special tokens in untrusted text must not be parsed as control tokens (`allowed_special` explicit) | github.com/karpathy/minbpe README | basis of T513 (`arena.llm.sanitize`) |
| autoresearch: fixed evaluator, fixed run budget, keep or discard, a log of every run, simplicity rule; needs one NVIDIA GPU | github.com/karpathy/autoresearch README | we keep the pattern, use a seeded search (S9), a step budget and files instead of git (S5) |
| nanochat: one `depth` dial, Muon plus AdamW, stages pretrain, mid-train, post-train; a GPT-2-level run costs about US$15 to 48 on rented GPUs | github.com/karpathy/nanochat README | paid run is a proposal only (owner decision: free only) |
| nanoGPT: about 300-line `model.py` and `train.py`; deprecated in favour of nanochat | github.com/karpathy/nanoGPT README | style reference for `arena.lab.tsfm.model` |
| llm.c checks every kernel against a PyTorch reference | github.com/karpathy/llm.c README | basis of the browser parity test (T516) |

## Industry-mirror sources (read 2026-12-07, T525)

Each page was opened on 2026-12-07 and its title, authors and date read from the page; nothing is quoted beyond one short sentence each.

- DeepAR: Probabilistic Forecasting with Autoregressive Recurrent Networks, Salinas, Flunkert, Gasthaus, arXiv 1704.04110 (submitted 2017-04-13).
- Chronos: Learning the Language of Time Series, Ansari et al., arXiv 2403.07815 (submitted 2024-03-12).
- A decoder-only foundation model for time-series forecasting (TimesFM), Das, Kong, Sen, Zhou, arXiv 2310.10688 (submitted 2023-10-14).
- DeepETA: How Uber Predicts Arrival Times Using Deep Learning, Binaykiya, Hu, Cirit, Uber Engineering blog, 2022-02-10: "a low-latency deep neural network architecture for global ETA prediction".
- Doubly Robust Policy Evaluation and Learning, Dudik, Langford, Li, ICML 2011, arXiv 1103.4601.
- A Contextual-Bandit Approach to Personalized News Article Recommendation, Li, Chu, Langford, Schapire, WWW 2010, arXiv 1003.0146.

## sql.js (T528, read 2026-12-07)
- `sql.js` 1.17.0 on the npm registry, released 2026-11-19, licence MIT (`third_party/licenses/sqljs.txt`); `dist/sql-wasm.js` and `dist/sql-wasm.wasm` copied unchanged; sha256 values in `third_party/sqljs.md`.

## Job postings behind the role pages (T580, read 2026-12-15)
Read in the planning session of the README, website and code polish (plan in
`docs/project/handoff/readme-site-code-polish.md`); the rows of `src/arena/site/pages/roles.py`
paraphrase the skills these postings ask for, not their text.
- AI engineer for LLM ops and evaluation, Munich: https://jobs.techstars.com/companies/auxilius-ai/jobs/83530063-ai-engineer-for-llm-ops-evaluation-m-f-d (evaluation loop, LLM-as-judge variance, cost and latency, observability, prompt regression).
- Google, senior product data scientist, Bengaluru: https://jobs.anitab.org/companies/google-24698/jobs/83438358-senior-product-data-scientist-aim (statistical analysis, SQL, recommendations from analysis).
- Walmart, staff software engineer (machine learning), India: https://jobs.anitab.org/companies/walmart/jobs/88809024-staff-software-engineer-machine-learning (models in production, low latency, reusable pipelines, code quality).
- Experiment design for data scientists was seen only in search summaries of other listings, not read in full.

## GitHub Actions pinned to commit SHAs (T590)
- Read 2026-12-16 with `git ls-remote https://github.com/<owner>/<repo> refs/tags/<tag>` (the
  peeled `^{}` commit for annotated tags). GitHub's hardening guide asks for a full-length
  commit SHA: https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions
- actions/checkout v7 `3d3c42e5aac5ba805825da76410c181273ba90b1`;
  actions/setup-python v7 `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0`;
  actions/upload-artifact v7 `cf430e030ddbb5b0abf93d22962f4752f3646cd9`;
  actions/cache v6 `55cc8345863c7cc4c66a329aec7e433d2d1c52a9`;
  actions/setup-node v7 `8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce`;
  actions/upload-pages-artifact v5 `fc324d3547104276b827a68afc52ff2a11cc49c9`;
  actions/deploy-pages v5 `368f82528645a54fb793d4d04e342629a3f51346`;
  aws-actions/configure-aws-credentials v6 `789683517d297d8e6dae7a179e3ab5483a61a739` (annotated tag, peeled);
  hashicorp/setup-terraform v4 `dfe3c3f87815947d99a8997f908cb6525fc44e9e`;
  helm/kind-action v1 `ef37e7f390d99f746eb8b610417061a60e82a6cc` (annotated tag, peeled).
