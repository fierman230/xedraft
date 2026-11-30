# Security

- `scripts/run-server.ps1` binds `llama-server` to **127.0.0.1** (this computer only). Don't change it to `0.0.0.0` unless you understand that anyone who can reach your machine on that port can then use the model. If you must expose it, put it behind authentication (`--api-key`) and a firewall.
- The tools in `tools/` only talk to loopback addresses and refuse other hosts.
- `scripts/build-windows.ps1` downloads llama.cpp from GitHub, its build dependencies, and the official `b12484` release zip, whose SHA-256 it checks. Review the scripts before running them.
- No binaries or model weights are distributed here.

Report a security problem through the repository's private vulnerability reporting (GitHub "Security" tab, "Report a vulnerability"), not a public issue.
