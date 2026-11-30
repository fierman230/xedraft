# Third-party notices and credits

## llama.cpp / ggml (code)

The files in patches/ modify llama.cpp and contain portions of it; those portions
remain under llama.cpp's MIT licence, reproduced in THIRD_PARTY_NOTICES.md.

The patches in `patches/` are changes to llama.cpp at build `b12484` (commit `8b8ca4c98e03d1b9af474db3f00aa23e6918923c`, <https://github.com/ggml-org/llama.cpp>). Each patch contains context lines and modified lines of llama.cpp source. llama.cpp is distributed under the MIT licence:

```
MIT License

Copyright (c) 2023-2026 The ggml authors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

**What is upstream and what is ours:** llama.cpp's multi-token-prediction (MTP) speculative decoding (`--spec-type draft-mtp`), its Qwen3.5-family model code, the Vulkan backend and its shaders, and the server are all upstream work. XeDraft adds only the opt-in changes listed in `patches/SERIES.md`: Xe2 workgroup and tile settings, a multi-column `gated_delta_net` shader variant, the reduced-vocabulary MTP draft head, and test/diagnostic hooks.

When you build, llama.cpp's own dependencies are fetched or vendored under their own licences (for example BoringSSL for the server's HTTPS support, and the libraries listed in llama.cpp's `licenses/` folder). This repository does not redistribute them.

## Methodology credit

- **sybil-solutions/inference-optimisation-skill** (MIT, revision `fda968e`): the working method was adapted from it: measure the baseline, compute ceilings, change one thing at a time between interleaved controls, record failures. Its scripts were **not** used or included; the tools here were written separately.
- **Reduced-vocabulary ("pruned") draft heads** for speculative decoding were reported earlier for vLLM and SGLang (via the reference above). XeDraft's contribution is an implementation for llama.cpp's Qwen3.5-family MTP head, with numerical verification. No novelty is claimed for the idea itself.

## Model (not included)

No model weights are included or redistributed. The results were measured with a **Qwen3.8 27B** GGUF quantized to **Q6_K**, whose metadata declares `general.license = apache-2.0`. Obtain a model yourself from its publisher under its own licence and terms. `docs/COMPATIBILITY.md` gives the exact file identity (SHA-256) of the file used.

## Trademarks

Intel, Arc and Xe are trademarks of Intel Corporation. Qwen is a trademark of its respective owner. Vulkan is a trademark of the Khronos Group. Their use here only identifies the hardware and software involved and implies no endorsement.
