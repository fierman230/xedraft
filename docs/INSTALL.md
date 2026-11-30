# Install and first run (Windows 11)

This takes about an hour, mostly downloads and compiling. You need about 60 GB of free disk space: about 24 GB for the model, about 10 GB for the tools and build.

## 1. Check your hardware

- **GPU:** Intel Arc Pro B70 (32 GB). This is the only GPU the results were measured on. Other Intel Xe2 GPUs may work but are untested. The model needs about 27 GB of GPU memory at the 65,536-token context used here, so a smaller card needs a shorter context (`-Context`).
- **RAM:** 32 GB or more recommended.
- **Driver:** a current Intel Arc graphics driver. The results used 32.0.101.8976.

## 2. Install the build tools (once)

Install these with their normal installers, or with `winget` in a terminal:

| Tool | winget id | Notes |
|---|---|---|
| Git | `Git.Git` | |
| CMake | `Kitware.CMake` | 3.21 or newer |
| Ninja | `Ninja-build.Ninja` | |
| Visual Studio 2022 Build Tools | `Microsoft.VisualStudio.2022.BuildTools` | In the installer, tick **"Desktop development with C++"** |
| Vulkan SDK | `KhronosGroup.VulkanSDK` | Sets `VULKAN_SDK`. The results used 1.4.357.0 |
| Python 3.10+ (optional) | `Python.Python.3.12` | Only for the tools in `tools/` |

For example:

```powershell
winget install --id Git.Git -e
```

**Open a new terminal** after installing, so the new `PATH` and `VULKAN_SDK` take effect.

## 3. Build

From the folder where you downloaded this repository:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build-windows.ps1 -WorkDir C:\hn
```

The script:

1. checks the patch files against `patches/SHA256SUMS`;
2. downloads llama.cpp at tag `b12484` (a shallow clone);
3. applies the 16 patches;
4. checks the patched tree against the pinned source tree hash;
5. builds `llama-server` with Vulkan;
6. obtains the official llama.cpp `b12484` Windows Vulkan ZIP (about 38 MB), requires the pinned SHA-256 before extraction, and stages the eight XeDraft-built modules alongside the stock dependencies.

Use a dedicated work directory that is new or empty, separate from any installed build or source checkout. The example writes to `C:\hn` and creates `C:\hn\stage\llama-server.exe`. Choose a fresh folder for each retry. If you already have the exact stock ZIP, keep it outside the build directory and pass `-ReleaseZip <path>`.

Problems? See [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

## 4. Get the model

Download a **Qwen3.8 27B GGUF in Q6_K that includes the MTP layer** from the model's publisher or a GGUF distributor you trust, and follow its licence. The file used for every result here is identified in [COMPATIBILITY.md](COMPATIBILITY.md) by SHA-256. A different file of the same name may differ, and only that exact file is qualified.

## 5. Run

Find your GPU's Vulkan device name:

```powershell
C:\hn\stage\llama-server.exe --list-devices
```

Look for the line with "Arc(TM) Pro B70", for example `Vulkan0`. Then start the server:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\run-server.ps1 -Server C:\hn\stage\llama-server.exe -Model D:\models\Qwen3.8-27B-Q6_K.gguf -Device Vulkan0
```

When the log shows the server is listening, open <http://127.0.0.1:19400/v1/models> in a browser to confirm it is up. Any OpenAI-compatible client can use `http://127.0.0.1:19400/v1` as its base URL. The server listens on this computer only. Stop it with **Ctrl+C**.

Other modes of the same script:

- `-Stock`: all XeDraft switches off (stock llama.cpp behaviour, still with MTP). Use it to compare, or as an instant fallback.
- `-NoDraftVocab`: keeps the kernel speedups and uses the full draft vocabulary. **Use this if you mostly write Chinese, Japanese or Korean** ([LIMITATIONS.md](LIMITATIONS.md)).
- `-NoMtp`: plain decoding without speculative drafting.

## 6. Check it on your machine (recommended)

Treat a local build as a new candidate. Check whether greedy outputs match and compare decode speed using the [benchmark environment](REPRODUCE.md#clean-environment-for-benchmarks) and the [public tools](../tools/README.md).
