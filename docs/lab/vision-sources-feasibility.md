# Real weather imagery (DWD radar) as an image source: feasibility note (T415)

Status: **note only, nothing built.** Read on 2026-11-28 from the pages named below; the owner decides (HUMAN_TODO H54).

## What exists

- The DWD open-data server `opendata.dwd.de/weather/radar/` lists `composite/`, `radolan/`, `radvor/`, `sites/`, `konrad3d/` and `mesocyclones/`.
  `composite/` holds the products `dmax`, `hg`, `hx`, `hymecng`, `pg`, `rs`, `rv`, `vii` and `wn`.
- A new file appears about every 5 minutes. Two examples from the listing: `composite_rv_20261127_1200.tar` (about 1.3 MB) and
  `composite_hx_20261127_1200-hd5` (about 0.65 MB). The format is a tar archive (`rv`) and, going by its name, HDF5 (`hx`).
- The folders showed about 1.5 to 2 days of files at the time of reading; no retention period is stated anywhere that was read.
- No ready-made PNG or JPEG files were found in `rv` or `hx` (the other product folders were not opened).

## Terms

- The open-data page points to the legal notice. That page says freely accessible geodata, which it defines to include all meteorological
  weather information with a location reference, may be reused under CC BY 4.0 with a source note. Radar composites fit that definition,
  but the page does not name them, so the owner should confirm that reading.
- Attribution wording was not read (the template page was not fetched). No limit on automated access or request rate was found on the pages read;
  the page says availability is not guaranteed.
- Not read: the product format documentation ("Erläuternde Dateien", FAQ).

## Problems for a forecaster

1. **Replay.** Only about two days are kept. A forecaster that uses radar must store what it saw at forecast time, or no past day can be replayed or
   evaluated. Images cannot go into the git ledger at this size (SPEC 15, lab rule L4); a release asset or a small derived image (for example one
   downscaled JPEG per city per morning, at most about 150 KB) would be needed.
2. **Decoding.** The files are not images. A new decoder (a new dependency or code) must turn them into pictures; that is a new technology (AGENTS 3).
3. **Value.** The questions are about the next day; the weather model's own forecast (MOSMIX, already in the context) is built from the same radar
   observations plus models. A picture of what rain looks like *now* is unlikely to add much for tomorrow. Radar would matter for questions about the
   next hours, which the project does not ask.
4. **Video.** A sequence of up to six frames could be sent as images (the API takes no video), at about 500 to 1,500 tokens each; the same replay and
   decoding problems apply.

## Recommendation

Do not build it now. The chart forecasters (T412, T413) test the question "does seeing help?" without any new source. If they show a gain on weather
questions, come back to this note and decide on a storage cap and a decoder. Decision for the owner: H54.
