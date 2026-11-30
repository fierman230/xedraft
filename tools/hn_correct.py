#!/usr/bin/env python3
"""Numerical-correctness gate: greedy token capture and tie-aware comparison.

  py -3 tools/hn_correct.py capture my-config.json --out results/correctness/<label>.jsonl [--tokens 64]
  py -3 tools/hn_correct.py compare results/correctness/REF.jsonl results/correctness/CAND.jsonl [--tie-margin 0.05]

capture  sends each fixed prompt in tools/prompts/correctness.jsonl to /completion with temperature 0,
         top_k 1 and n_probs 5, and stores the generated token ids with the top-5 log-probabilities.
compare  walks both sequences in lockstep. The first position where the token ids differ is a
         DIVERGENCE unless the reference itself had a near-tie there (top-1 minus top-2 log-prob below
         --tie-margin, or the candidate's token is inside the reference's tied set): then the row is
         UNDETERMINED, as in the golden-gate convention. After the first
         divergence the sequences are conditioned on different text, so only the prefix is comparable.
         It also reports top-1 agreement and a top-k log-prob distance over the comparable prefix.

This proves "same computation within tolerance". It does NOT prove output quality: that is the
quality suite's job (docs/BENCHMARKS.md "Numerical correctness vs output quality").
Equivalence is only expected between runs of the SAME weights; across quantizations use KLD
(llama-perplexity --kl-divergence) instead.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hn_common import HarnessError, check_base_url, http_json, load_config, utc_now  # noqa: E402

PROMPTS = Path(__file__).resolve().parent / "prompts" / "correctness.jsonl"


def parse_probs(res: dict) -> list[dict]:
    """Normalise llama-server completion_probabilities (old 'probs' and new 'top_logprobs' layouts)."""
    out = []
    for entry in res.get("completion_probabilities") or []:
        tok_id = entry.get("id")
        top = []
        if "top_logprobs" in entry:
            for alt in entry["top_logprobs"]:
                top.append((alt.get("id"), float(alt.get("logprob"))))
        elif "probs" in entry:
            for alt in entry["probs"]:
                p = float(alt.get("prob", 0.0))
                top.append((alt.get("id", alt.get("tok_str")), math.log(p) if p > 0 else -1e9))
        out.append({"id": tok_id, "token": entry.get("token", entry.get("content")), "top": top})
    return out


def capture(cfg: dict, base: str, out: str, n_tokens: int) -> int:
    rows = [json.loads(l) for l in PROMPTS.read_text(encoding="utf-8").splitlines() if l.strip()]
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        for row in rows:
            body = {"prompt": row["prompt"], "n_predict": n_tokens, "temperature": 0, "top_k": 1,
                    "seed": 42, "n_probs": 5, "cache_prompt": False, "return_tokens": True}
            res = http_json(base, "/completion", body)
            probs = parse_probs(res)
            ids = [p["id"] for p in probs] if probs and probs[0]["id"] is not None else res.get("tokens") or []
            rec = {"id": row["id"], "prompt_sha256": hashlib.sha256(row["prompt"].encode()).hexdigest(),
                   "tokens": ids, "probs": probs, "text": res.get("content", ""),
                   "run_label": cfg["run_label"], "model": cfg["model"], "engine": cfg["engine"],
                   "decoding": cfg["decoding"], "recorded_utc": utc_now()}
            fh.write(json.dumps(rec) + "\n")
    print(f"captured {len(rows)} prompts -> {out}")
    return 0


def compare_rows(ref: dict, cand: dict, tie_margin: float) -> dict:
    rt, ct = ref["tokens"], cand["tokens"]
    rp = {i: p for i, p in enumerate(ref.get("probs") or [])}
    cp = {i: p for i, p in enumerate(cand.get("probs") or [])}
    n = min(len(rt), len(ct))
    status, first = "exact", None
    exact = 0
    dist, agree, compared = [], 0, 0
    for i in range(n):
        if i in rp and i in cp and rp[i]["top"] and cp[i]["top"]:
            compared += 1
            ra = dict((t, lp) for t, lp in rp[i]["top"])
            ca = dict((t, lp) for t, lp in cp[i]["top"])
            agree += int(rp[i]["top"][0][0] == cp[i]["top"][0][0])
            shared = set(ra) & set(ca)
            if shared:
                dist.append(max(abs(ra[t] - ca[t]) for t in shared))
        if rt[i] == ct[i]:
            exact += 1
            continue
        first = i
        top = rp.get(i, {}).get("top") or []
        if len(top) >= 2:
            margin = top[0][1] - top[1][1]
            tied = {t for t, lp in top if top[0][1] - lp < tie_margin}
            status = "undetermined" if (margin < tie_margin or ct[i] in tied) else "divergent"
        else:
            status = "divergent"
        break
    if first is None and len(rt) != len(ct):
        status, first = "length-mismatch", n
    return {"id": ref["id"], "status": status, "first_divergence": first, "matched_prefix": exact,
            "ref_len": len(rt), "cand_len": len(ct),
            "top1_agreement": (agree / compared) if compared else None,
            "max_abs_logprob_delta_median": (sorted(dist)[len(dist) // 2] if dist else None)}


def _read_capture(path: str) -> dict:
    rows = {}
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        pid = row["id"]
        if pid in rows or not isinstance(row["tokens"], list) or not row["tokens"]:
            raise ValueError(f"{path}: repeated prompt or empty token sequence for {pid}")
        if any(type(token) is not int or token < 0 for token in row["tokens"]):
            raise ValueError(f"{path}: invalid token sequence for {pid}")
        rows[pid] = row
    return rows


def comparison_result(ref_path: str, cand_path: str, tie_margin: float) -> dict:
    result = {"incumbent": Path(ref_path).stem, "candidate": Path(cand_path).stem,
              "gate": "INCONCLUSIVE", "reason": "", "rows": [], "counts": {}}
    try:
        ref, cand = _read_capture(ref_path), _read_capture(cand_path)
        panel = [json.loads(line) for line in PROMPTS.read_text(encoding="utf-8").splitlines() if line.strip()]
        expected = {p["id"]: hashlib.sha256(p["prompt"].encode()).hexdigest() for p in panel}
        if not expected or set(ref) != set(expected) or set(cand) != set(expected):
            raise ValueError("captures must each cover the complete fixed prompt panel")
        for pid, digest in expected.items():
            if ref[pid]["prompt_sha256"] != digest or cand[pid]["prompt_sha256"] != digest:
                raise ValueError(f"prompt identity mismatch for {pid}")
            row = compare_rows(ref[pid], cand[pid], tie_margin)
            result["rows"].append(row)
            status = row["status"]
            result["counts"][status] = result["counts"].get(status, 0) + 1
    except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
        result["reason"] = str(exc)
        return result

    statuses = set(result["counts"])
    if statuses == {"exact"}:
        result.update(gate="PASS", reason="All greedy token sequences match on the fixed panel.")
    elif statuses <= {"exact", "undetermined"}:
        result["reason"] = "Near-tie differences require review."
    else:
        result.update(gate="FAIL", reason="Divergence or length mismatch on the fixed panel.")
    return result


def compare(ref_path: str, cand_path: str, tie_margin: float) -> int:
    result = comparison_result(ref_path, cand_path, tie_margin)
    print(json.dumps(result, indent=2))
    return {"PASS": 0, "FAIL": 1, "INCONCLUSIVE": 2}[result["gate"]]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("capture")
    c.add_argument("config")
    c.add_argument("--out", required=True)
    c.add_argument("--tokens", type=int, default=64)
    c.add_argument("--allow-any-port", action="store_true")
    c.add_argument("--run-label", help="override run_label recorded in the capture")
    m = sub.add_parser("compare")
    m.add_argument("reference")
    m.add_argument("candidate")
    m.add_argument("--tie-margin", type=float, default=0.05)
    args = ap.parse_args(argv)
    if args.cmd == "capture":
        cfg = load_config(args.config)
        if args.run_label:
            cfg["run_label"] = args.run_label
        return capture(cfg, check_base_url(cfg["base_url"], args.allow_any_port), args.out, args.tokens)
    return compare(args.reference, args.candidate, args.tie_margin)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except HarnessError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
