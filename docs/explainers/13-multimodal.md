# Multimodal forecasters: letting a model look at a chart (T409 to T416)

## What it is

Three experimental forecasters (all off by default, outside the headline board and the ensemble):

- `llm_vision`: the `llm_context` prompt plus a chart of the as-of data.
- `llm_vision_only`: the chart, the question and the rule, no numbers. An evaluation arm only; it shows whether the model really reads the picture.
- `agent_vision`: the `agent` plus a `get_chart` tool that returns the chart as an image inside the tool result.

The research question: *does seeing the data help, compared with reading the same numbers as text?*

## How it works

1. The morning job stores the as-of context of each question (the snapshot). `arena.vision.render.render_charts` draws an 800x450 PNG from that same
   context with Pillow: the series the site also plots, the question's threshold as a dashed line, a mark at the last day of data. It draws nothing after the
   as-of time (a test checks the last day).
2. The PNG is wrapped in an `ImageBlock` and sent before the text (`UserText.images`; for tool results `ToolResults.images`). The Anthropic adapter turns
   it into an `image` content block (base64). The OpenAI-compatible client and the local model raise `ModalityUnsupported`, which becomes a recorded skip.
3. The ledger does not store image bytes. The forecast records each image's SHA-256, size and renderer version; `arena vision rebuild` redraws the images
   from the snapshot and compares the hashes. The same context gives the same bytes (no randomness, fixed Pillow version, which is part of the version string).
4. The budget guard counts visual tokens: `ceil(w/28) x ceil(h/28)`, at most 4,784 per image; 493 for a chart.

## Why built this way

- **No new source, no leakage.** Charts come from the as-of context the text forecasters already see, so the only difference between arms is the format.
- **Reproducible.** A hash per image plus a rebuild command gives an audit trail without storing megabytes in git (SPEC 15).
- **Honest attribution.** `llm_vision_only` exists so that a gain of `llm_vision` is credited to the picture only if the model also forecasts from the picture alone.

## What was rejected

- **Audio and video**: the Claude Messages API has no audio or video input (checked 2026-11-28, `docs/SOURCES.md`). Audio would need a transcription provider (an
  account, cost and terms: owner only). Video could only be a few frames. Recorded as a proposal.
- **Real weather radar now**: DWD radar composites are tar and HDF5 files, kept for about two days, and add little for next-day questions
  (`docs/lab/vision-sources-feasibility.md`). Waits for the owner (H54).
- **matplotlib or a headless browser**: heavy dependencies and non-deterministic bytes. Pillow was already pinned.
- **Storing PNGs in the ledger**: size (SPEC 15, L4).
- **A text fallback when no image can be sent**: it would be a different forecaster under the same id (I6); the forecast is skipped with a reason.

## Status

Built and tested offline (FakeLLM). The pre-registered paid evaluation (`lab/prereg/vision-charts-r1.md`, four hypotheses, 330 replayed questions) waits for the
owner (H53). Nothing is live.

## Ten questions an interviewer may ask

1. **Why would a chart help a language model at all?** It might not; that is the test. A chart shows trend and distance to a threshold at a glance, but the model already has the numbers. The prior is a small effect or none.
2. **How do you know a gain comes from the picture?** The chart-only arm and the attribution rule: credit the picture only if the model beats the base rate from the chart alone.
3. **How do you prevent leakage?** The chart is drawn from the stored as-of context; a test checks that no day after the as-of time is drawn; the hash is rebuilt from the snapshot.
4. **Why not store the images?** Size, and they are reproducible; the hash proves what the model saw.
5. **What if the renderer changes?** A new revision and a new version string; the old forecasts keep their hashes. Pillow's version is in the version string.
6. **What does an image cost?** About 493 visual tokens for 800x450, roughly 30 to 40% on top of a one-shot prompt; the run's cost is estimated before dispatch and capped.
7. **Why no audio or video?** The API takes neither. Video would be frames; audio needs a transcription provider the project has no account for.
8. **What happens on a provider without vision?** A skip with `ModalityUnsupported`, never a text-only answer under the vision id.
9. **What would convince you to switch it on?** The pre-registered H-V1 or H-V2 met with H-V3 and H-V4, then an owner decision and a frozen version; even then it stays experimental.
10. **What would you say if it shows nothing?** That, on these topics and this chart style, the model gains nothing from seeing the data it can already read; published like any other result.
