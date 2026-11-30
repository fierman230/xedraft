# Benchmarks and qualification results (v1)

All numbers come from **one machine**, measured on 2026-11-29. Each comparison ran **between alternating controls** in the same session (control, candidate, control). Read every number with its labels:

- decode vs prefill;
- speculative (MTP) vs conventional;
- GPU-domain energy vs whole-system energy.

The machine-readable summaries are in [`../evidence/`](../evidence/).

## Setup

| | |
|---|---|
| GPU | Intel Arc Pro B70, 32 GB (Xe2), PCIe 5.0 x8, Resizable BAR on, driver 32.0.101.8976 (Vulkan 1.4.356) |
| Host | AMD Ryzen 9 9950X3D, 64 GB DDR5-6000, Windows 11 Pro (build 26300) |
| Model | Qwen3.8 27B, GGUF Q6_K with one MTP layer (identity in [COMPATIBILITY.md](COMPATIBILITY.md)) |
| Server | `llama-server`, 1 slot, context 65,536, batch/ubatch 512, flash attention on, f16 KV cache, all layers on the B70, reasoning budget 768 tokens |
| MTP | `--spec-type draft-mtp --spec-draft-n-max 3 --spec-draft-sampling probabilistic` |
| Builds compared | **Stock**: official llama.cpp b12484 release for the performance bracket. **v1**: the qualified staged payload with [all six switches](SWITCHES.md). The native numerical panel used instrumented builds and a bridge to the frozen payload. See [REPRODUCE.md](REPRODUCE.md) |

## 1. Numerical identity

Full-vocabulary logits were captured through a native probe for 70 probe rows each: decode and prefill, speculative verification widths 1–4, rollback after a rejected draft, a partial matrix tile (n = 385) and a 4,096-token context.

| Comparison | Result |
|---|---|
| Stock vs stock (floor) | 70/70 byte-identical |
| Stock vs v1 with switches **unset** | **70/70 byte-identical** |
| v1 switches unset vs **set** | **70/70 byte-identical** (each optimised kernel was proven to run, from the dispatch log) |
| Qualified binaries vs an instrumented build of the published source tree | 70/70 byte-identical |
| Greedy generation, v1 vs stock MTP | 8/8 sequences matched (465 generated token IDs). Stored log-probability difference was 0.0 |

The draft head scores IDs 0–98,303 plus an aligned high-ID tail that retains control tokens. In the recorded live trace, 16 of 1,428 draft selections came from that tail and zero from the masked middle range. The target verifier uses its full vocabulary.

**Scope.** The 70/70 result compares corresponding paths across the tested builds, including the frozen-module bridge. Within the candidate, 3/30 batched verification rows and 0/18 rollback rows were byte-identical to their sequential diagnostic counterparts. The result is limited to this panel and configuration. It does not establish equivalence to sequential execution, and it does not guarantee identical logits from every clean rebuild. A fresh build needs its own checks.

## 2. Decode speed (tokens per second, server-reported)

Five prompt types (prose, code, JSON, multi-step reasoning, scientific explanation) at temperature 1.0, top-p 0.95, top-k 20, thinking on, with 5 repetitions each. The final column uses the mean of the two control medians before rounding.

| Prompt type | Stock + MTP (control A / control B) | v1 + MTP | v1 vs mean of controls |
|---|---|---|---|
| Prose | 36.84 / 36.13 | 40.96 | +12.3 % |
| Code | 36.15 / 37.44 | 41.67 | +13.3 % |
| JSON | 40.87 / 43.91 | 51.52 | +21.5 % |
| Reasoning | 40.80 / 39.94 | 46.08 | +14.1 % |
| Scientific | 31.88 / 31.77 | 36.58 | +14.9 % |

Each gain is larger than the control-to-control spread. For reference, **stock without MTP** decoded 19.8 tok/s in a separate session on the same machine (two controls, 19.76 each). Most of the gain over plain decoding comes from llama.cpp's own MTP.

**Speculative decoding varies by content.** Speed depends on how often drafts are accepted, which depends on the text. Median draft acceptance in real agent use was about 0.83 at k = 3. Chinese is a known weak case ([LIMITATIONS.md](LIMITATIONS.md)).

## 3. Prompt processing (cold, cache off)

| Prompt length | Stock + MTP | v1 | Change |
|---|---|---|---|
| 512 tokens | about 852 tok/s | 930 tok/s | +9.1 % |
| 4,096 tokens | about 948 tok/s | 1,042 tok/s | +9.9 % |

In real use with 16–43K-token prompts, v1 processed 776–964 tok/s (an uncached first turn of an agent session).

## 4. Energy

The energy counter is **Intel IGCL power domain 0 of the B70 (the GPU domain)**. It is *not* whole-board, host or wall-socket energy: it reads about 26 W at idle while the whole board draws about 43 W. Values are gross (idle not subtracted), over each arm's request window.

| Arm (same session) | GPU-domain J per decode token | Mean GPU-domain power | Server decode tok/s |
|---|---|---|---|
| Stock + MTP, control A | 4.859 | 179.3 W | 37.2 |
| **v1 + MTP** | **4.201** | **176.8 W** | **42.4** |
| Stock + MTP, control B | 4.849 | 179.3 W | 37.2 |

**v1 uses 13.5 % less GPU-domain energy per generated token** than the matched controls, at essentially the same power (−1.4 %). The saving comes from finishing each token sooner, not from drawing less power. For prompt processing, the GPU-domain energy per token is 9.3 % lower.

For context, stock *without* MTP used 8.96 J per token in a separate session, so MTP itself roughly halves energy per token.

*Reconciliation note:* an earlier internal figure of −15.6 % compared v1 against a stock+MTP arm from a *different* session (4.98 J). The matched same-session comparison above (−13.5 %) is the one to use.

## 5. Output quality

A 158-item graded suite (tool calling, instruction following, grounded answering), run at the 768-token reasoning budget. Scores are substantive / strict / reliable:

| Route | Score |
|---|---|
| Stock, no MTP | 152 / 152 / 158 |
| Stock + MTP | 155 / 153 / 158 |
| v1 + MTP | 154 / 153 / 158 |

v1 passed its pre-registered non-inferiority test against both: the paired bootstrap lower bound of the score difference had to stay above −2 points. It was −1.90 / −1.90 (substantive / strict) against stock + MTP, and 0.00 / −1.27 against no MTP, with no tool-use or reliability losses.

**Limitation.** The 158-item suite is private. The public tools support greedy and speed comparisons, and the archived numerical verdict covers the native probe panel described in §1.

## 6. In real use

Through an agent front-end on the same machine, 22/22 acceptance steps passed: multi-turn work, coding, strict JSON, tool calls and a 43K-token long-context retrieval. Decode was 39–56 tok/s (median about 48) with MTP. GPU memory use was 27.2 GB of 32 GB at 65K context.

## 7. Not measured

- Other GPUs, drivers, models, quantizations or operating systems.
- Whole-system or wall-socket energy.
- Batch sizes or parallel slots above 1.
- MTP draft depth other than 3 (under evaluation for a later version).
- Long-run stability beyond the acceptance sessions.
