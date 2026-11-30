# Tools

Python 3.10+ standard library only. They talk only to a `llama-server` on this computer (127.0.0.1), on ports 19400–19439 unless you pass `--allow-any-port`.

| Script | What it does |
|---|---|
| `hn_bench.py perf <config>` | Cold prefill (512 / 4,096 tokens), warm prefill, decode by prompt type and time-to-first-token, from the server's own timings. Appends rows to a local ledger (`results/ledger.jsonl` by default) |
| `hn_bench.py show` | Summarise the ledger (median, min, max; fewer than 5 samples is flagged) |
| `hn_correct.py capture <config> --out <file>` | Greedy (temperature 0) generation on 8 fixed prompts, with top-5 log-probabilities |
| `hn_correct.py compare <ref> <cand>` | Token-by-token comparison of two captures (divergence, near-ties, top-1 agreement) |
| `spirv_equiv.py <out.json> <a ggml-vulkan.dll> <b ggml-vulkan.dll>` | Are the embedded GPU shaders of two builds identical? |

## Example: does my build match stock, and is it faster?

1. Copy `example-config.json` to `my-config.json`. Fill in the model name, quant and SHA-256 (`Get-FileHash <model.gguf>`); these only label the results.
2. Start the server in stock mode on port 19400 (`run-server.ps1 ... -Stock`). Then:
   ```
   python tools\hn_correct.py capture my-config.json --out stock.jsonl
   python tools\hn_bench.py perf my-config.json --reps 5
   ```
3. Stop it (Ctrl+C), start it again **without** `-Stock`, set `"run_label"` to `v1` in `my-config.json`, and run the same two commands, writing `--out v1.jsonl`.
4. Repeat the stock run once more with `"run_label": "stock-B"`, so you have controls on both sides.
5. Compare:
   ```
   python tools\hn_correct.py compare stock.jsonl v1.jsonl
   python tools\hn_bench.py show
   ```
   Check whether greedy outputs match on the shipped prompts and whether v1 decode beats both stock controls. See [the benchmark environment](../docs/REPRODUCE.md#clean-environment-for-benchmarks) to reproduce the published settings.

Set `HN_PROTECTED_PORTS` (comma-separated) to stop the tools from ever touching ports of services you rely on.
