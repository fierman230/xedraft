# XeDraft v1: faster Qwen3.8-27B decoding on Intel Arc Pro B70 (llama.cpp, Vulkan)

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24689377.svg)](https://doi.org/10.5281/zenodo.24689377)

*XeDraft was developed under the working name "HardwareNative". The `HN` in switch names (`GGML_VK_HN_*`, `HN_MTP_DRAFT_VOCAB`), tool names (`hn_*.py`) and patch comments comes from that name. They are kept unchanged so the published source matches the tested source exactly.*

XeDraft is a set of **16 small, opt-in patches to [llama.cpp](https://github.com/ggml-org/llama.cpp)** (build `b12484`). They speed up one specific setup:

- an **Intel Arc Pro B70** (Xe2 "Battlemage", 32 GB) on **Windows 11 with Vulkan**;
- running **Qwen3.8-27B in Q6_K** with llama.cpp's built-in **multi-token prediction (MTP)** speculative decoding.

On that setup, measured between alternating controls on one machine:

| | Stock llama.cpp b12484 with MTP k=3 | XeDraft v1 ("Tier B") |
|---|---|---|
| Decode speed, median by prompt type | 36–44 tok/s (scientific 32) | **41–52 tok/s (scientific 37), +12.3 % to +21.5 %** |
| Cold prompt processing (512 / 4,096 tokens) | about 852 / 948 tok/s | **930 / 1,042 tok/s, +9 % / +10 %** |
| GPU-domain energy per generated token | 4.85 J | **4.20 J, −13.5 %** (same power, less time per token; not wall-socket energy) |
| Full-vocabulary logits vs stock | n/a | **byte-identical** on 70/70 probe rows for corresponding tested paths (switches off *and* on) |
| Graded quality, 158 items, 768-token reasoning budget | 155 / 153 / 158 | 154 / 153 / 158 (difference within the pre-registered −2 point margin) |

For comparison, stock *without* MTP decodes about 19.8 tok/s on the same card. Most of the end-to-end gain over a plain setup comes from llama.cpp's own MTP; XeDraft adds the last 12–22 %. Details and caveats: [docs/BENCHMARKS.md](docs/BENCHMARKS.md).

**XeDraft switches are off by default.** The switches-off and switches-on qualification builds matched clean stock on the 70 tested full-vocabulary logit rows for corresponding execution paths. See [the benchmark scope](docs/BENCHMARKS.md#1-numerical-identity) and [the six switches](docs/SWITCHES.md).

## What it changes

All changes are in llama.cpp source; nothing here is a binary.

1. **Mat-vec rows per workgroup on Xe2** for Q6_K and Q8_0 (decode is about 87 % mat-vec).
2. **A larger Q6_K mat-mat tile and staging-buffer aliasing** for prompt processing.
3. **A multi-column `gated_delta_net` shader** (the Qwen3.5/3.8 linear-attention layers), 4 columns per subgroup.
4. **A reduced-vocabulary MTP draft head.** The draft scores IDs 0–98,303 plus an aligned high-ID tail that retains control tokens. The middle range is masked in the draft. The target model still verifies with its full vocabulary. See the prior work in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
5. **Instrumentation** (off by default) used to prove the above: a pipeline-dispatch log and a full-vocabulary-logits hook.

Some patches in the series add experiments that were measured and **rejected** (slower or not exact). They are kept because later patches build on the same code, and they are documented as "do not use" in [docs/SWITCHES.md](docs/SWITCHES.md).

## Is this for you?

- **Yes, to try it:** you have an Arc Pro B70 (or possibly another Xe2 GPU; untested), Windows, the Vulkan SDK and Visual Studio Build Tools, and you're comfortable building llama.cpp from source. Start with [docs/INSTALL.md](docs/INSTALL.md).
- **Not qualified:** other GPUs, other models or quantizations, Linux, other llama.cpp versions. The patches may build and run there, but the speedups and the numerical checks were only measured on the setup above. See [docs/COMPATIBILITY.md](docs/COMPATIBILITY.md) and [docs/LIMITATIONS.md](docs/LIMITATIONS.md).
- **Known weakness:** with the reduced draft vocabulary, **Chinese text decodes slower** than stock MTP. Unset `HN_MTP_DRAFT_VOCAB` for CJK-heavy use. See [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

## Repository layout

| Path | What |
|---|---|
| `patches/` | The 16 patches (`git am` onto llama.cpp `b12484`), with `SHA256SUMS` and `SERIES.md` |
| `scripts/` | `build-windows.ps1` (clone, patch, build) and `run-server.ps1` (start `llama-server` with the qualified settings on localhost) |
| `tools/` | Standard-library Python: a speed benchmark, a greedy-output comparison, and a shader-identity check |
| `docs/` | Install, reproduce, benchmarks, switches, compatibility, limitations, troubleshooting |
| `evidence/` | Sanitized summaries of the qualification results behind the numbers above |

## Licence and credits

MIT ([LICENSE](LICENSE)). The patches modify llama.cpp (MIT, © The ggml authors); see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The source changes, scripts and documentation were written with AI assistance and reviewed and measured on real hardware; see [AI_DISCLOSURE.md](AI_DISCLOSURE.md). This is an independent project, not affiliated with or endorsed by Intel, the ggml/llama.cpp project or the Qwen team.
