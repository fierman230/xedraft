# Compatibility

**v1 is qualified for exactly one configuration.** Everything else is untested: it might work, might be slower, or might not build. Nothing here is a claim of general compatibility.

## Qualified

| Component | Qualified value |
|---|---|
| GPU | Intel Arc Pro B70, 32 GB (Xe2 "Battlemage", BMG-G31) |
| GPU driver | Intel 32.0.101.8976 (Vulkan 1.4.356) |
| OS | Windows 11 Pro, build 26300, x64 |
| llama.cpp | `b12484` (`8b8ca4c98e03`) + these 16 patches |
| Build | MSVC 14.44.35207, Vulkan SDK 1.4.357.0, Ninja, Release |
| Model | Qwen3.8 27B, GGUF, Q6_K, with one MTP (NextN) layer: SHA-256 `539041d2cf400b02f53a53cae54339ea65103d276645a34a68eac1c8d69a9db3`, 23,860,565,728 bytes, `general.license = apache-2.0` |
| Server settings | 1 slot, context 65,536, batch/ubatch 512, flash attention, f16 KV, all layers on GPU, MTP k = 3 probabilistic, reasoning budget 768 |

## Expected behaviour elsewhere (not measured)

| Situation | What to expect |
|---|---|
| Any GPU that is not Intel Xe2 | The kernel switches apply only on Intel Xe2 code paths; other GPUs keep the stock kernels. `HN_MTP_DRAFT_VOCAB` is not GPU-specific, so it still applies. Speed effect unknown |
| Other Intel Xe2 GPUs (e.g. Arc B580/B570) | The switches activate, but the tuned values (rows, tile sizes) were chosen on the B70 and may be slower. Measure against `-Stock` |
| Other Qwen3.5-family models with an MTP layer | The draft-vocabulary switch applies; the 98,304 cut-off was chosen from this model's token statistics. Unmeasured |
| Models without an MTP layer | MTP can't run (`-NoMtp`). The Q6_K and Q8_0 kernel switches still apply to matching weight types |
| Other quantizations (Q4_K_M, Q8_0, …) | The Q6_K tile applies only to Q6_K weights. The row settings cover `q6_K` and `q8_0`. Unmeasured |
| Linux | Not built or tested. The `gated_delta_net` multi-column pipeline is only enabled on Windows in v1 |
| Other llama.cpp versions | The patches target `b12484` and may not apply to other versions. Re-qualify after any rebase |
| Multiple slots / batching | Not measured (all results are single-stream) |
| Smaller GPU memory | Reduce `-Context`. Partial CPU offload was not tested |
