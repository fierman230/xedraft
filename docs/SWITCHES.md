# Switches

The experimental switches are opt-in and read at server startup. For a stock control, use the clean-environment procedure in [REPRODUCE.md](REPRODUCE.md#clean-environment-for-benchmarks).

## The six qualified switches (v1)

| Variable | Value | Effect | Where it helps |
|---|---|---|---|
| `GGML_VK_HN_XE2_MMVQ_ROWS` | `q6_K=2,q8_0=4` | Rows per workgroup in the quantized mat-vec shader, per weight type | Decode, and MTP verification batches |
| `GGML_VK_HN_XE2_MMVQ_ROWS_MIN_COLS` | `2` | Apply the row setting only from 2 columns up (keeps single-token decode on the stock path) | Speculative verification widths 2–4 |
| `GGML_VK_HN_XE2_MMQ_STAGE_ALIAS` | `1` | Stage the quantized mat-mat epilogue in the B-matrix shared-memory buffer instead of a separate one, which lets the 512-wide Q6_K tile below fit in shared memory | Prompt processing |
| `GGML_VK_HN_XE2_MMQ_TILE_Q6K` | `512,64,512,32,32,32,2,16` | A larger Q6_K mat-mat tile (applies only above the stock large-tile threshold) | Prompt processing |
| `GGML_VK_HN_XE2_GDN_COLS` | `4` | Process 4 columns per subgroup in the `gated_delta_net` (linear attention) shader | Decode and prefill of Qwen3.5-family models |
| `HN_MTP_DRAFT_VOCAB` | `98304` | The draft scores IDs 0–98,303 plus an aligned high-ID tail that retains control tokens. The target verifies with its full vocabulary | MTP decode in English, code, JSON, German and Spanish. The tested Chinese prompts were slower |

The values are tuned for the Arc Pro B70. Corresponding paths across clean stock, keys-off and keys-on comparison builds matched on all 70 tested full-vocabulary logit rows. See the panel and sequential diagnostics in [BENCHMARKS.md](BENCHMARKS.md#1-numerical-identity).

The cutoff changes which drafts can be proposed and their acceptance rate. Observed correctness applies to the recorded panel and builds.

## Diagnostic switches (off in normal use)

| Variable | Effect |
|---|---|
| `GGML_VK_HN_LOG_PIPELINE` | Log which Vulkan pipeline each operation dispatches (proves which kernel ran) |
| `HN_FULL_LOGITS` | Return full-vocabulary logits from `/completion` (numerical verification; large responses, slow) |

## Rejected experiments (do not use)

Kept in the series because later patches touch the same code. Each was measured and rejected:

| Variable | Why rejected |
|---|---|
| `GGML_VK_HN_XE2_SPLIT_K` | **Changes results** (mean KL divergence 5e-4 vs stock) |
| `GGML_VK_HN_XE2_MM_TILE`, `GGML_VK_HN_XE2_MMQ_TILE`, `GGML_VK_HN_XE2_MMQ_M_TILE` | Generic tile overrides for exploration; superseded by the Q6_K-only tile |
| `GGML_VK_HN_MMVQ_A_REUSE` | No gain |
| `GGML_VK_HN_Q6K_MM_VEC4` | No gain |
| `GGML_VK_HN_XE2_CM1_INT` | Slower |
| `GGML_VK_HN_XE2_MMQ_TILE_Q6K_MIN_N` | Tuning knob for the Q6_K tile; the default (stock's large-tile threshold) is the qualified setting |

## Upstream switch used in every run

`GGML_VK_DISABLE_HOST_VISIBLE_VIDMEM=1` (stock llama.cpp) was set in all qualified runs, stock controls included. `scripts/run-server.ps1` sets it too.
