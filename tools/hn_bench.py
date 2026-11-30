#!/usr/bin/env python3
"""XeDraft performance and long-context harness for llama.cpp-compatible servers.

Usage (from the workspace root, against an ALREADY RUNNING experiment server):
  py -3 tools/hn_bench.py perf   my-config.json  [--reps 5] [--ledger results/ledger.jsonl]
  py -3 tools/hn_bench.py needle my-config.json  [--lengths 8192,32768] [--depths 0.1,0.5,0.9]
  py -3 tools/hn_bench.py show   [--ledger results/ledger.jsonl] [--label <run_label>]

What it measures, kept apart (docs/BENCHMARKS.md "Distinctions"):
  prefill_cold   unique prompt, prompt cache off, n_predict 1     -> server prompt tok/s + wall s
  prefill_warm   same long prefix, cache on, short new suffix       -> reuse wall s + cached tokens
  decode         chat prompts per category (prose/code/json)        -> server predicted tok/s, draft stats
  decode_depth   decode after an L-token prefix                     -> tok/s at depth (long-context decay)
  ttft           streamed short chat request                        -> wall time to first token
Token counts come from the server (timings/usage), never from stream chunks.
"""
from __future__ import annotations

import argparse
import contextlib
import random
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from hn_common import (HarnessError, append_ledger, check_base_url, http_json, http_stream,  # noqa: E402
                       load_config, read_ledger, summarize, utc_now)

WORDS = ("amber basin cedar delta ember fjord granite harbor island juniper kestrel lagoon meadow "
         "nickel orchard prairie quarry ridge summit tundra upland valley willow xenon yarrow zephyr "
         "anchor beacon canyon dune estuary forest glacier hollow inlet jetty knoll ledge marsh").split()

DEFAULT_DECODE_PROMPTS = {
    "prose": "Write a detailed, plain-language explanation of how a city water treatment plant works, step by step.",
    "code": "Write a complete Python module implementing an LRU cache class with get, put, resize and stats methods, with docstrings and unit tests.",
    "json": "Return a JSON array of 40 objects, each with fields id (integer 1-40), name (a made-up city), lat, lon (floats) and population (integer). Output only the JSON.",
}


def filler_text(n_words: int, seed: int) -> str:
    rng = random.Random(seed)
    out = []
    for i in range(n_words):
        out.append(rng.choice(WORDS))
        if i % 14 == 13:
            out.append(".")
    return " ".join(out)


def tokenize(base: str, text: str) -> list[int]:
    res = http_json(base, "/tokenize", {"content": text, "add_special": False})
    toks = res.get("tokens", [])
    return [t["id"] if isinstance(t, dict) else int(t) for t in toks]


class Prompts:
    """Exact-length token prompts built from one tokenized filler, so lengths are real tokenizer counts."""

    def __init__(self, base: str, max_tokens: int, seed: int = 1234):
        words = max(256, int(max_tokens * 1.1))
        ids: list[int] = []
        while len(ids) < max_tokens + 64:
            ids = tokenize(base, filler_text(words, seed))
            words = int(words * 1.5) + 64
        self.ids = ids
        self.base = base

    def make(self, n_tokens: int, unique: bool) -> list[int]:
        if unique:
            nonce = tokenize(self.base, f"Run {uuid.uuid4().hex}. ")
            body = self.ids[: max(0, n_tokens - len(nonce))]
            return nonce + body
        return self.ids[:n_tokens]


def looping(text: str, n: int = 8, threshold: float = 0.5) -> bool:
    """Flag degenerate output: share of repeated word 8-grams above threshold (an inflated decode
    rate from a model looping over a list is not a speed result; idea from the sybil skill review)."""
    words = text.split()
    grams = [tuple(words[i:i + n]) for i in range(max(0, len(words) - n + 1))]
    if len(grams) < 50:
        return False
    return 1.0 - len(set(grams)) / len(grams) > threshold


def garbage(text: str) -> bool:
    """Flag numerically corrupted output: one character dominating a long answer ("!!!!", "????"),
    or replacement characters. Used as a W1 stop condition (numerical corruption)."""
    t = text.strip()
    if len(t) < 40:
        return False
    top = max(t.count(ch) for ch in set(t))
    return top / len(t) > 0.5 or t.count("�") > 3


def timings_of(res: dict) -> dict:
    t = dict(res.get("timings") or {})
    keep = {k: t[k] for k in ("prompt_n", "prompt_ms", "predicted_n", "predicted_ms", "cache_n",
                              "draft_n", "draft_n_accepted", "prompt_per_second", "predicted_per_second") if k in t}
    return keep


def rate(n, ms):
    try:
        return float(n) / (float(ms) / 1000.0) if n and ms else None
    except (TypeError, ZeroDivisionError):
        return None


def base_record(cfg: dict, kind: str) -> dict:
    return {
        "kind": kind,
        "run_label": cfg["run_label"],
        "engine": cfg["engine"],
        "model": cfg["model"],
        "decoding": cfg["decoding"],
        "server_args": cfg.get("server_args"),
        "device": cfg.get("device"),
        "context_size": cfg.get("context_size"),
        "notes": cfg.get("notes"),
    }


def run_perf(cfg: dict, base: str, reps: int, ledger: str) -> dict:
    lengths = cfg.get("prefill_lengths", [512, 4096, 16384])
    depths = cfg.get("decode_depths", [])
    decode_tokens = int(cfg.get("decode_tokens", 256))
    props = {}
    try:
        props = http_json(base, "/props")
    except HarnessError:
        pass
    session = {"started_utc": utc_now(), "props_excerpt": {k: props.get(k) for k in
               ("build_info", "model_path", "total_slots", "n_ctx") if k in props}}
    prompts = Prompts(base, max(lengths + depths + [256]))
    report: dict = {}

    # Warm-up: one untimed request so the first sample is not a load artefact (cold START is a separate metric).
    http_json(base, "/completion", {"prompt": prompts.make(64, unique=True), "n_predict": 4, "cache_prompt": False})

    for n in lengths:
        rates, walls = [], []
        for _ in range(reps):
            body = {"prompt": prompts.make(n, unique=True), "n_predict": 1, "cache_prompt": False, "temperature": 0}
            t0 = time.perf_counter()
            res = http_json(base, "/completion", body)
            wall = time.perf_counter() - t0
            t = timings_of(res)
            r = rate(t.get("prompt_n"), t.get("prompt_ms"))
            rates.append(r)
            walls.append(wall)
            append_ledger(ledger, {**base_record(cfg, "prefill_cold"), "target_tokens": n, "timings": t,
                                   "wall_s": wall, "prompt_tok_s": r, "session": session})
        report[f"prefill_cold_{n}"] = {"tok_s": summarize(rates), "wall_s": summarize(walls)}

        # Warm: prime once, then measure the same prefix + a short unique suffix.
        prefix = prompts.make(n, unique=False)
        http_json(base, "/completion", {"prompt": prefix, "n_predict": 1, "cache_prompt": True, "temperature": 0})
        wwalls, cached = [], []
        for _ in range(reps):
            suffix = tokenize(base, f" Question {uuid.uuid4().hex[:8]}:")
            t0 = time.perf_counter()
            res = http_json(base, "/completion", {"prompt": prefix + suffix, "n_predict": 1,
                                                    "cache_prompt": True, "temperature": 0})
            wall = time.perf_counter() - t0
            t = timings_of(res)
            wwalls.append(wall)
            cached.append(t.get("cache_n"))
            append_ledger(ledger, {**base_record(cfg, "prefill_warm"), "target_tokens": n, "timings": t,
                                   "wall_s": wall, "session": session})
        report[f"prefill_warm_{n}"] = {"wall_s": summarize(wwalls), "cache_n": summarize([c for c in cached if c is not None])}

    categories = cfg.get("decode_prompts", DEFAULT_DECODE_PROMPTS)
    thinking = bool(cfg.get("thinking", False))
    samp = dict(cfg.get("sampling") or {})
    base_seed = int(samp.get("seed", 42))
    for cat, text in categories.items():
        rates, accept = [], []
        drafted = accepted = 0
        for rep_idx in range(reps):
            body = {"messages": [{"role": "user", "content": text}], "max_tokens": decode_tokens,
                    "temperature": float(samp.get("temperature", 0)), "top_k": int(samp.get("top_k", 1)),
                    "seed": base_seed + (rep_idx if samp.get("vary_seed") else 0),
                    "chat_template_kwargs": {"enable_thinking": thinking}}
            for opt in ("top_p", "min_p", "presence_penalty", "repeat_penalty", "reasoning_budget_tokens"):
                if opt in samp:
                    body[opt] = samp[opt]
            started = utc_now()
            t0 = time.perf_counter()
            res = http_json(base, "/v1/chat/completions", body)
            wall = time.perf_counter() - t0
            finished = utc_now()
            t = timings_of(res)
            r = rate(t.get("predicted_n"), t.get("predicted_ms"))
            rates.append(r)
            spec = None
            if t.get("draft_n"):
                acc = int(t.get("draft_n_accepted", 0))
                accept.append(acc / t["draft_n"])
                drafted += int(t["draft_n"])
                accepted += acc
                spec = {"drafted": int(t["draft_n"]), "accepted": acc, "rejected": int(t["draft_n"]) - acc,
                        # tokens emitted per target forward pass; predicted_n counts emitted tokens
                        "verify_steps_est": (t.get("predicted_n") or 0) - acc}
            msg = ((res.get("choices") or [{}])[0].get("message") or {})
            content = msg.get("content") or ""
            reasoning = msg.get("reasoning_content") or ""
            append_ledger(ledger, {**base_record(cfg, "decode"), "category": cat, "timings": t, "decode_tok_s": r,
                                   "request_started_utc": started, "recorded_utc": finished, "wall_s": wall,
                                   "thinking": thinking, "sampling": samp or {"temperature": 0, "top_k": 1},
                                   "spec": spec, "looping": looping(content), "garbage": garbage(content),
                                   "think_leak": "</think>" in content, "reasoning_chars": len(reasoning),
                                   "content_chars": len(content), "content_head": content[:160],
                                   "usage": res.get("usage"), "finish": (res.get("choices") or [{}])[0].get("finish_reason"),
                                   "session": session})
        report[f"decode_{cat}"] = {"tok_s": summarize(rates), "draft_acceptance": summarize(accept) if accept else None,
                                   "draft_totals": ({"drafted": drafted, "accepted": accepted, "rejected": drafted - accepted,
                                                     "acceptance": round(accepted / drafted, 4)} if drafted else None)}

    for d in depths:
        rates = []
        for _ in range(max(3, reps // 2)):
            body = {"prompt": prompts.make(d, unique=True), "n_predict": 128, "ignore_eos": True,
                    "cache_prompt": False, "temperature": 0}
            started = utc_now()
            t0 = time.perf_counter()
            res = http_json(base, "/completion", body, timeout=3600)
            wall = time.perf_counter() - t0
            finished = utc_now()
            t = timings_of(res)
            r = rate(t.get("predicted_n"), t.get("predicted_ms"))
            rates.append(r)
            append_ledger(ledger, {**base_record(cfg, "decode_depth"), "depth_tokens": d, "timings": t,
                                   "decode_tok_s": r, "wall_s": wall, "request_started_utc": started,
                                   "recorded_utc": finished, "session": session})
        report[f"decode_depth_{d}"] = {"tok_s": summarize(rates)}

    ttfts = []
    for _ in range(reps):
        body = {"messages": [{"role": "user", "content": f"Say hello in five words. ({uuid.uuid4().hex[:6]})"}],
                "max_tokens": 16, "temperature": 0, "stream": True,
                "chat_template_kwargs": {"enable_thinking": False}}
        started = utc_now()
        t0 = time.perf_counter()
        first = None
        # closing(): the stream is abandoned after the first token; close the socket deterministically
        with contextlib.closing(http_stream(base, "/v1/chat/completions", body)) as events:
            for arrived, event in events:
                delta = ((event.get("choices") or [{}])[0].get("delta") or {})
                if delta.get("content") or delta.get("reasoning_content"):
                    first = arrived - t0
                    break
        wall = time.perf_counter() - t0
        ttfts.append(first)
        append_ledger(ledger, {**base_record(cfg, "ttft"), "ttft_s": first, "wall_s": wall,
                               "request_started_utc": started, "recorded_utc": utc_now(), "session": session})
    report["ttft_short"] = {"s": summarize([x for x in ttfts if x is not None])}
    return report


NEEDLE_Q = "What is the access code for vault {vault}? Reply with the code only."


def run_needle(cfg: dict, base: str, lengths: list[int], depths: list[float], ledger: str) -> dict:
    results = {}
    for n in lengths:
        for depth in depths:
            rng = random.Random(f"needle-{n}-{depth}")  # reproducible needles across runs and models
            vault = rng.choice(WORDS).upper()
            code = f"{rng.choice(WORDS).upper()}-{rng.randint(1000, 9999)}"
            needle = f" The access code for vault {vault} is {code}. "
            # Size the haystack in tokens with the server tokenizer.
            words = int(n * 0.9)
            hay = filler_text(words, seed=n)
            ids = tokenize(base, hay)
            while len(ids) > n - 200:
                words = int(words * 0.95)
                hay = filler_text(words, seed=n)
                ids = tokenize(base, hay)
            cut = int(len(hay) * depth)
            doc = hay[:cut] + needle + hay[cut:]
            body = {"messages": [{"role": "user", "content": doc + "\n\n" + NEEDLE_Q.format(vault=vault)}],
                    "max_tokens": 32, "temperature": 0, "top_k": 1, "seed": 42,
                    "chat_template_kwargs": {"enable_thinking": False}}
            t0 = time.perf_counter()
            res = http_json(base, "/v1/chat/completions", body, timeout=3600)
            wall = time.perf_counter() - t0
            text = (((res.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
            ok = code in text
            results[f"{n}@{depth}"] = ok
            append_ledger(ledger, {**base_record(cfg, "needle"), "target_tokens": n, "depth": depth,
                                   "expected": code, "answer": text[:200], "pass": ok, "wall_s": wall,
                                   "usage": res.get("usage"), "timings": timings_of(res)})
    return results


def show(ledger: str, label: str | None) -> None:
    rows = [r for r in read_ledger(ledger) if not label or r.get("run_label") == label]
    if not rows:
        print("no rows")
        return
    groups: dict = {}
    for r in rows:
        key = (r.get("run_label"), r.get("kind"), r.get("target_tokens") or r.get("category") or r.get("depth_tokens"))
        val = r.get("prompt_tok_s") or r.get("decode_tok_s") or r.get("ttft_s") or r.get("wall_s")
        groups.setdefault(key, []).append(val)
    print(f"{'run_label':40} {'kind':14} {'param':>8} {'n':>3} {'median':>10} {'min':>10} {'max':>10}")
    for (lab, kind, param), vals in sorted(groups.items(), key=lambda kv: tuple(str(x) for x in kv[0])):
        s = summarize([v for v in vals if isinstance(v, (int, float))])
        if s.get("n"):
            flag = " *" if s.get("label") else ""
            print(f"{str(lab)[:40]:40} {kind:14} {str(param):>8} {s['n']:>3} {s['median']:>10.2f} {s['min']:>10.2f} {s['max']:>10.2f}{flag}")
    print("* fewer than 5 samples: not a claim (docs/BENCHMARKS.md)")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("perf", "needle"):
        p = sub.add_parser(name)
        p.add_argument("config")
        p.add_argument("--ledger", default="results/ledger.jsonl")
        p.add_argument("--allow-any-port", action="store_true")
        p.add_argument("--run-label", help="override run_label (ctl-A / cand / ctl-B from one config)")
        if name == "perf":
            p.add_argument("--reps", type=int, default=5)
        else:
            p.add_argument("--lengths", default="8192,32768")
            p.add_argument("--depths", default="0.1,0.5,0.9")
    s = sub.add_parser("show")
    s.add_argument("--ledger", default="results/ledger.jsonl")
    s.add_argument("--label")
    args = ap.parse_args(argv)

    if args.cmd == "show":
        show(args.ledger, args.label)
        return 0
    cfg = load_config(args.config)
    if args.run_label:
        cfg["run_label"] = args.run_label
    base = check_base_url(cfg["base_url"], allow_any_port=args.allow_any_port)
    if args.cmd == "perf":
        if args.reps < 5:
            print("note: reps < 5 -> results are labelled insufficient-samples", file=sys.stderr)
        report = run_perf(cfg, base, args.reps, args.ledger)
    else:
        report = run_needle(cfg, base, [int(x) for x in args.lengths.split(",")],
                            [float(x) for x in args.depths.split(",")], args.ledger)
    import json
    print(json.dumps(report, indent=2, default=str))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except HarnessError as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(2)
