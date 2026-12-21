---
title: Forecast Arena
emoji: 📈
colorFrom: blue
colorTo: gray
sdk: gradio
sdk_version: 6.33.1
python_version: "3.12"
app_file: app.py
pinned: false
license: mit
short_description: Compare daily forecasts, query results and replay a model
tags:
- mcp-server
- forecasting
- evaluation
- calibration
---

# Forecast Arena

> Research project, not advice of any kind. Forecasts are published before the answer exists and
> are never edited; the git `ledger` branch of
> [JASHD12/forecast-arena](https://github.com/JASHD12/forecast-arena) is the source of truth and
> this Space reads a copy of it.

Every morning the project asks about 25 yes/no questions using public data on electricity,
weather, exchange rates, crypto and Wikipedia attention. Baselines, a classical ML model
and language models publish probabilities before the outcomes are known. When does an
AI agent beat the simpler alternatives?

- **Compare forecasts** opens the question with the widest spread of timely forecasts in
  the newest eligible batch. Search for another question, check the rule and see Brier
  scores when the outcome arrives. Official and rehearsal standings carry separate labels.
- **Guided SQL** pairs three questions with editable read-only DuckDB queries. Try a
  threshold estimate separately. These estimates never enter the locked record.
- **GPU replay** compares Qwen2.5-1.5B-Instruct with its QLoRA adapter on a frozen
  evaluation question. Editing the prompt removes the recorded comparison. GPU
  availability depends on quota.
- **MCP tools** provides connection instructions for the five read-only tools. The GPU
  stays outside MCP.

The app keeps no input and requires no sign-in. Its publish workflow uses
`apps/hf_space/` in the repository. Open **Technical details** to inspect the code commit,
the ledger copy and the forecast timestamps.

## Data

The Space reads the dataset
[Jash700/forecast-arena](https://huggingface.co/datasets/Jash700/forecast-arena), a copy of the
ledger rebuilt by code: four tables, `forecasts`, `questions`, `resolutions` and `skips`, whose
columns are documented on the dataset card. Its `MANIFEST.json` names the ledger commit; the
**Compare forecasts** tab shows the commit and chain hash under **Technical details**.

## Licence and citation

The app's code is MIT, like the repository. The record (forecasts, outcomes, scores) is
CC BY 4.0; source data keeps its own terms, listed on the dataset card. To cite the record:

```bibtex
@misc{forecast_arena_2026,
  title        = {Forecast Arena: the public forecast record},
  author       = {{Forecast Arena contributors}},
  year         = {2026},
  howpublished = {Hugging Face dataset Jash700/forecast-arena, copied from the ledger branch of JASHD12/forecast-arena},
  url          = {https://huggingface.co/datasets/Jash700/forecast-arena}
}
```
