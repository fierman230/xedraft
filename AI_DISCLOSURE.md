# AI-assisted development

This project was developed with substantial help from AI coding agents. The source patches, test and benchmark scripts, and this documentation were largely written by AI agents (Anthropic Claude, with an OpenAI Codex agent doing independent audits and Google Antigravity for some implementation work), working under a human owner's direction and approval.

What that means in practice:

- **Every claim is measured, not generated.** Speed, energy, numerical-identity and quality results come from runs on the real hardware, between interleaved controls, with recorded logs. The numbers in `docs/BENCHMARKS.md` are summarised in machine-readable form in `evidence/`.
- **Independent checking.** Key results were re-derived by a separate agent from the raw logs, and the numerical checks compare full-vocabulary logits byte for byte rather than relying on judgement.
- **Human approval gates.** The owner separately approved the recorded GPU experiments, deployment to the reference machine, and preparation of a source release. Publication requires a separate explicit owner approval.
- **Limits.** AI-written code can contain mistakes that tests don't catch. Review the patches yourself before you rely on them, especially outside the qualified setup.

**Contributing upstream:** llama.cpp has its own rules for AI-assisted contributions (disclosure, full human understanding of every line, human-written PR text). This repository is **not** an upstream pull request. Anyone who wants to propose parts of it to llama.cpp must follow llama.cpp's `CONTRIBUTING.md` and `AGENTS.md` personally.
