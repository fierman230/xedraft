# Reproducing v1

## What is reproducible, and what isn't

| Item | Status | Evidence |
|---|---|---|
| **Source tree** | A clean replay of the 16 patches on `b12484` produced tree `a438ed7e2b11c624361eab26b31a66444a77f1b5`. The build script checks that hash | `evidence/source-tree-check.json` |
| **GPU shaders** | The 1,586 comparable embedded SPIR-V regions matched byte for byte in order across the qualified DLL and one independent clean build. The scan omitted its last region | `evidence/reproducibility.json` |
| **Binaries** | **Not bit-for-bit reproducible.** Your build differs from the qualified one in file bytes | below |
| **Numerical behaviour** | The qualified payload and instrumented rebuild matched on 70/70 tested full-vocabulary logit rows for corresponding execution paths | `evidence/qualification-summary.json` and [BENCHMARKS.md](BENCHMARKS.md#1-numerical-identity) |
| **Speed and energy** | Specific to the machine in [BENCHMARKS.md](BENCHMARKS.md). Expect different absolute numbers on any other system | — |

### Why the binaries differ

The qualified binaries and a clean rebuild agree on toolchain and options:

- MSVC 14.44.35207 `/O2 /Ob2 /DNDEBUG`;
- Ninja;
- Vulkan SDK 1.4.357.0 `glslc`;
- `GGML_VULKAN=ON GGML_NATIVE=OFF GGML_CPU=OFF GGML_BACKEND_DL=ON LLAMA_BUILD_BORINGSSL=ON`.

All eight replacement files differed in SHA-256 between the qualified payload and the clean build. The comparison identified these build-environment differences:

1. **Absolute source paths** (from `__FILE__` in assertion messages, and in bundled libraries). These change with the folder you build in.
2. **The build commit ID.** The qualified payload reports `65496b3-dirty`. A clean build from the published tree embeds a different ID.
3. **`LLAMA_USE_PREBUILT_UI`**: ON (upstream default) for the qualified build, OFF in `build-windows.ps1` (no web-UI download). The qualified route runs with `--no-ui`.

Different string lengths can shift addresses and link layout. The disassembly comparison masked addresses, immediates, and control-flow targets:

- The compared masked chunks matched for `ggml.dll`, `mtmd.dll` and the `llama-server.exe` launcher.
- For `ggml-vulkan.dll`, 9,319 of 9,321 compared masked chunks matched.
- `ggml-base`, `llama`, `llama-common` and `llama-server-impl` have a few to a few dozen differing chunks. These weren't individually attributed, because no debug symbols were produced.

Some host-code differences remain unattributed. Masked disassembly and the shader comparison do not establish whole-binary equivalence.

## What to do with your own build

Treat it as a **new build that needs its own check**. In order of effort:

1. **Shaders:** `python tools/spirv_equiv.py out.json <qualified ggml-vulkan.dll> <your ggml-vulkan.dll>` compares embedded SPIR-V. It needs a qualified DLL to compare against, which this repository does not distribute. Without one, use steps 2–3.
2. **Greedy outputs.** Capture the eight shipped prompts on the official stock release and your v1 build, then compare the sequences. You can also check the keys-off path of your patched build separately.
3. **Speed.** Use the clean benchmark setup below. Run `tools/hn_bench.py perf` with five repetitions in each of three arms, stock, v1, then stock again. Compare the candidate against both controls.
4. **Full qualification.** The reference campaign also used a native full-vocabulary logit probe for corresponding decode, prefill, speculative widths 1–4 and rollback paths, a frozen-module bridge, live dispatch traces, and a private scored quality panel. The native probe, observer and bridge orchestration, and private scoring fixtures are outside this release. Qualify a fresh build against the paths and workloads you intend to use.

## Build environment used for v1

| | |
|---|---|
| OS | Windows 11 Pro, build 26300 |
| Compiler | Visual Studio 2022 Build Tools, MSVC 14.44.35207, x64 |
| CMake / Ninja | CMake 4.4.4, Ninja |
| Vulkan SDK | 1.4.357.0 |
| Upstream | llama.cpp `b12484` = `8b8ca4c98e03d1b9af474db3f00aa23e6918923c` |
| CMake options | `-G Ninja -DCMAKE_BUILD_TYPE=Release -DGGML_VULKAN=ON -DGGML_NATIVE=OFF -DGGML_CPU=OFF -DGGML_BACKEND_DL=ON -DLLAMA_BUILD_BORINGSSL=ON` (BoringSSL 0.20261105.0) (plus `LLAMA_USE_PREBUILT_UI`, see above) |


The XeDraft build uses `GGML_CPU=OFF`, so it produces no CPU backend. The qualified payload is the official `llama-b12484-bin-win-vulkan-x64.zip` release (SHA-256 `7b3e8d08c7a309cc527be2074d73c4b9ecda76f9e021eae5feccb9fbb11f9595`; 45 files used unchanged: CPU backends, tools, `libomp`) with the 8 rebuilt modules `ggml`, `ggml-base`, `ggml-vulkan`, `llama`, `llama-common`, `llama-server-impl`, `mtmd` and `llama-server.exe` copied over it. `build-windows.ps1` stages the same way.

## Clean environment for benchmarks

Use a fresh PowerShell session for each arm and run the executable from its own payload directory. Clear inherited overrides in that session before setting the values in [SWITCHES.md](SWITCHES.md). This changes only the current process environment.

```powershell
Get-ChildItem Env: | Where-Object { $_.Name -match '^(GGML_|HN_|LLAMA_ARG_|VK_)' } |
    ForEach-Object { Remove-Item -LiteralPath ("Env:" + $_.Name) }
$env:GGML_VK_DISABLE_HOST_VISIBLE_VIDMEM = '1'
```

Set the six v1 switches for the candidate only. Use the official `b12484` payload for both stock arms. The launcher clears the six listed switches. For the benchmark, invoke `llama-server.exe` directly with the arguments below, plus `-m <model.gguf> --device <verified Vulkan device> --host 127.0.0.1 --port 19400`. The convenience launcher uses its own cache and load defaults.

```
-np 1 -c 65536 -b 512 -ub 512 -fa on -ctk f16 -ctv f16 --fit off --gpu-layers all --cache-ram 0 --no-cache-idle-slots --no-ui --no-slots -sm none --load-mode none --reasoning-budget 768 --no-mmproj --spec-type draft-mtp --spec-draft-n-max 3 --spec-draft-sampling probabilistic --log-timestamps --log-verbosity 4
```

Use the same pinned model, physical GPU, prompt panel, sampling and seed settings, and decode cap in all arms. For the reference speed bracket, thinking was on, temperature was 1.0, top-p was 0.95, top-k was 20, seeds varied by repetition, and the output cap was 1,024 tokens. Use the harness's cold-prefill requests with `cache_prompt:false` for uncached prompt processing. Report warm prefill separately. Record the effective environment, loaded build, and exact argv for each arm.
