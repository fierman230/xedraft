# Troubleshooting and rollback

## Rollback (fastest first)

1. **Switch off the v1 settings.** Start in a clean environment and use `run-server.ps1 -Stock`. This clears the six v1 switches. The keys-off comparison matched clean stock on the recorded panel. Use official b12484 binaries when you need the shipped stock control.
2. **Turn off one feature:** `-NoDraftVocab` (keep kernels, full draft vocabulary), or start `llama-server` yourself and leave out the variable you suspect ([SWITCHES.md](SWITCHES.md)).
3. **Go back to stock binaries:** use the official llama.cpp `b12484` release, or any other version, as before. XeDraft installs nothing system-wide; delete the `-WorkDir` folder to remove it completely.

The scripts never write environment variables permanently. If you set any `GGML_VK_HN_*` or `HN_*` variables yourself in System Settings, remove them there.

## Build problems

| Symptom | Fix |
|---|---|
| `git ... failed`, "Filename too long" | The script enables `core.longpaths` for its own clone. If it persists, move `-WorkDir` to a short path such as `C:\hn` |
| `patched tree ... differs from the qualified tree` | A patch file was changed or saved with different line endings. Re-download the repository; don't open patch files in an editor that rewrites line endings. `SHA256SUMS` catches most cases first |
| `git am` conflict | Verify the source and patch checksums, then retry in a new empty `-WorkDir` |
| `VULKAN_SDK is not set` | Install the Vulkan SDK, then open a **new** terminal |
| `No Visual Studio installation ... found` | Install VS 2022 Build Tools with "Desktop development with C++" |
| CMake can't download a dependency | llama.cpp's build fetches some dependencies (e.g. BoringSSL) from the internet. Check proxy and firewall settings |
| Release ZIP SHA-256 mismatch | The build stops before ZIP extraction. Obtain the exact official b12484 Windows Vulkan asset and retry with a new empty work directory |

## Runtime problems

| Symptom | Fix |
|---|---|
| Model loads on the wrong GPU | Always pass `-Device` with the name from `--list-devices` (for example `Vulkan0`). The Arc line contains "Arc(TM) Pro B70" |
| Out of memory while loading | Close other GPU programs, or reduce `-Context` (each halving saves several GB) |
| No speedup | Check the startup log mentions the MTP draft, and that you didn't pass `-Stock`. Compare `tools/hn_bench.py perf` runs alternating `-Stock`, v1, `-Stock`. Other GPUs fall back to stock kernels |
| Slow on Chinese/Japanese/Korean | Use `-NoDraftVocab` ([LIMITATIONS.md](LIMITATIONS.md)) |
| Different text than stock at temperature > 0 | Expected: sampling is random. Compare greedy outputs (`tools/hn_correct.py`) instead |
| `--list-devices` shows no Vulkan device | Update the Intel graphics driver; check `vulkaninfo --summary` from the Vulkan SDK |
| Port already in use | Pass `-Port` with a free port (the tools expect 19400–19439 unless you pass `--allow-any-port`) |
