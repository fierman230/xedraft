# Patch series

Apply in order with `git am` onto llama.cpp tag `b12484` (commit `8b8ca4c98e03d1b9af474db3f00aa23e6918923c`). The verified replay produces tree `a438ed7e2b11c624361eab26b31a66444a77f1b5`. The build script checks this tree hash and the patch hashes in `SHA256SUMS`. See [REPRODUCE.md](../docs/REPRODUCE.md) for the relationship to the qualified binaries.

The patch headers say "of 17" because they were exported from a longer development branch. Patch 17 is later, unqualified work and is not included.

The runtime switches are opt-in. Clean stock and the qualified keys-off comparison build matched on 70/70 recorded full-vocabulary logit rows for corresponding paths.

| # | Change | Switch | Status in v1 |
|---|---|---|---|
| 0001 | Xe2 mat-vec (MMVQ) rows per workgroup, per quant type | `GGML_VK_HN_XE2_MMVQ_ROWS`, `GGML_VK_HN_XE2_MMVQ_ROWS_MIN_COLS` | **Used** (`q6_K=2,q8_0=4`, min cols 2) |
| 0002 | Xe2 mat-mat tile override; split-K | `GGML_VK_HN_XE2_MM_TILE`, `…_MMQ_TILE`, `…_MMQ_M_TILE`, `…_SPLIT_K` | Not used. **Split-K changes results (rejected)**; the generic tile overrides were superseded by 0012 |
| 0003 | Pipeline dispatch log | `GGML_VK_HN_LOG_PIPELINE` | Diagnostic only |
| 0004 | Q6_K MMVQ A-block reuse across columns | `GGML_VK_HN_MMVQ_A_REUSE` | Rejected (no gain) |
| 0005 | Full-vocabulary logits in `/completion` | `HN_FULL_LOGITS` | Diagnostic only (numerical verification) |
| 0006 | 4-wide Q6_K mat-mat A load | `GGML_VK_HN_Q6K_MM_VEC4` | Rejected (no gain) |
| 0007 | int8 cooperative-matrix MMQ pipelines on Xe2 | `GGML_VK_HN_XE2_CM1_INT` | Rejected (slower) |
| 0008 | Fixes for 0007's probe | (0007's switch) | Only active with 0007 |
| 0009 | Full-logits fix (sampled-candidates API) | (0005's switch) | Diagnostic |
| 0010 | Full-logits: use `numeric_limits` infinity | (0005's switch) | Diagnostic |
| 0011 | Quantized mat-mat epilogue staging aliasing | `GGML_VK_HN_XE2_MMQ_STAGE_ALIAS` | **Used** (`1`) |
| 0012 | Q6_K-only large mat-mat tile on Xe2 | `GGML_VK_HN_XE2_MMQ_TILE_Q6K` (+ `…_MIN_N`) | **Used** (`512,64,512,32,32,32,2,16`) |
| 0013 | 0012's default minimum N equals stock's large-tile threshold | (0012's switch) | Used with 0012 |
| 0014 | Reduced-vocabulary MTP draft head (Qwen3.5-family) | `HN_MTP_DRAFT_VOCAB` | **Used** (`98304`) |
| 0015 | Draft head: align the control-token tail view to 256 bytes | (0014's switch) | Used with 0014 |
| 0016 | Multi-column `gated_delta_net` subgroup shader | `GGML_VK_HN_XE2_GDN_COLS` | **Used** (`4`) |

The ids in brackets in each patch subject (`AG-006`, …) are internal work-item numbers.
