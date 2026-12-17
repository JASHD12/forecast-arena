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
short_description: Live forecasting benchmark; query it, replay a tuned model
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

Every morning the project asks about 25 yes/no questions about the next day from live public
data (electricity prices, weather, exchange rates, crypto, Wikipedia attention). Baselines, a
classical ML model and LLMs each publish a probability before the answer exists, and every
forecast is scored. The research question: when does an LLM agent beat a classical model at
forecasting, and when does it not?

- **Record**: the open questions with their locked probabilities, the latest outcomes, the
  official standings, and which ledger commit this copy is.
- **Fine-tuned model on a GPU**: a frozen test question run through Qwen2.5-1.5B-Instruct and the
  project's QLoRA adapter, next to the score recorded for that question and its outcome. An
  evaluation replay, not the live record.
- **Ask the record**: read-only SQL, and an estimate for a typed threshold (labelled, not a
  forecast).
- **Use it from your AI client**: this Space is an MCP server with five read-only tools.

No sign-in, no storage, no input kept. The app is built from `apps/hf_space/` of the repository
by its publish workflow; the code commit is shown in the footer.

## Data

The Space reads the dataset
[Jash700/forecast-arena](https://huggingface.co/datasets/Jash700/forecast-arena), a copy of the
ledger rebuilt by code: four tables, `forecasts`, `questions`, `resolutions` and `skips`, whose
columns are documented on the dataset card. Its `MANIFEST.json` names the ledger commit; the
footer of the Space shows which copy it read.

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
