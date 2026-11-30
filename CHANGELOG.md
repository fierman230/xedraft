# Changelog

## v1.0.0 (2026-11-29)

First public release: the source patches and documentation for the "Tier B" configuration that was qualified and has been in daily use on the reference machine since 2026-11-29.

- 16 opt-in patches on llama.cpp `b12484` (source tree `a438ed7e…`).
- Six qualified switches: Xe2 mat-vec rows, Q6_K large tile with staging aliasing, multi-column `gated_delta_net`, reduced-vocabulary MTP draft head ([docs/SWITCHES.md](docs/SWITCHES.md)).
- Qualification against stock llama.cpp + MTP on an Arc Pro B70:
  - byte-identical full-vocabulary logits on 70/70 recorded probe rows for corresponding paths across the tested builds;
  - quality non-inferior (158 items);
  - decode +12.3 % to +21.5 %, prefill +9 % / +10 %;
  - GPU-domain energy per token −13.5 %.
- Windows build and run scripts, a standard-library benchmark and correctness toolkit, and sanitized evidence.
- Known limitation: Chinese decodes slower with the reduced draft vocabulary (`-NoDraftVocab` workaround).
