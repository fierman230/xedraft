# Contributing

Reports from other hardware are the most useful contribution: whether it builds, whether `-Stock` and v1 give identical greedy output, and alternating-control speed numbers.

## Reporting results

Open an issue with:

- GPU, driver version, OS build, model file (name, quantization, SHA-256 if you can);
- the exact `run-server.ps1` or `llama-server` command;
- `tools/hn_bench.py perf` results for `-Stock`, v1, `-Stock` (in that order, 5 repetitions);
- `tools/hn_correct.py compare` output, stock vs v1.

Please don't post anything private: logs can contain file paths, user names or prompts.

## Changes

- Every switch must stay **opt-in**; unset must mean stock behaviour.
- A kernel change needs a numerical check: byte-identical results, or an explicit, measured divergence that you state plainly. It also needs speed measured between alternating controls (control, change, control, n ≥ 5).
- One change per pull request. Report failures and slowdowns too; a rejected idea with data is useful.
- Python tools use the standard library only. PowerShell scripts must run on Windows PowerShell 5.1.

## AI-assisted contributions

AI-assisted work is welcome here if you **say how AI was used** in the pull request and have reviewed and tested every line yourself. See [AI_DISCLOSURE.md](AI_DISCLOSURE.md) for how this project itself was made.

## Upstream

This is not the llama.cpp repository. To propose a change to llama.cpp, follow **their** `CONTRIBUTING.md` and `AGENTS.md`, which have their own rules for AI-assisted code.
