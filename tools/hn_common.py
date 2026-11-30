"""Shared helpers for the XeDraft harness.

Standard library only. Nothing here installs packages, touches drivers or opens
non-loopback connections.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import platform
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HARNESS_VERSION = "0.1.0"

# Ports the harness must never benchmark against (services you rely on day to day), so a run can never load or
# hammer them by mistake. Defaults are common local-AI ports; add your own as a comma-separated list in
# HN_PROTECTED_PORTS, e.g. set HN_PROTECTED_PORTS=8080,5000
PRODUCTION_PORTS = {3000: "common web UI port", 11434: "Ollama default port"}
for _p in filter(None, (s.strip() for s in os.environ.get("HN_PROTECTED_PORTS", "").split(","))):
    PRODUCTION_PORTS[int(_p)] = "HN_PROTECTED_PORTS"

# Ports reserved for experiments (pass --allow-any-port to use another).
EXPERIMENT_PORTS = range(19400, 19440)

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1", "[::1]"}


class HarnessError(RuntimeError):
    pass


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def check_base_url(base_url: str, allow_any_port: bool = False) -> str:
    """Return a normalised base URL or raise if it is not a safe experiment endpoint."""
    parsed = urllib.parse.urlparse(base_url)
    if parsed.scheme != "http":
        raise HarnessError(f"base_url must be plain http on loopback, got {base_url!r}")
    host = parsed.hostname or ""
    if host not in LOOPBACK_HOSTS and f"[{host}]" not in LOOPBACK_HOSTS:
        raise HarnessError(f"refusing non-loopback host {host!r}: experiments stay on this machine")
    port = parsed.port
    if port is None:
        raise HarnessError("base_url must include an explicit port")
    if port in PRODUCTION_PORTS:
        raise HarnessError(f"port {port} belongs to production ({PRODUCTION_PORTS[port]}); use 19400-19439")
    if not allow_any_port and port not in EXPERIMENT_PORTS:
        raise HarnessError(f"port {port} is outside the experiment range 19400-19439 (pass --allow-any-port to override)")
    return base_url.rstrip("/")


def http_json(base: str, path: str, body: dict | None = None, timeout: float = 600.0) -> dict:
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(base + path, data=data, method="GET" if body is None else "POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:  # keep the server's own message
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise HarnessError(f"HTTP {exc.code} from {path}: {detail}") from exc


def http_stream(base: str, path: str, body: dict, timeout: float = 600.0):
    """Yield (arrival_time, event_dict) for each SSE data line."""
    req = urllib.request.Request(base + path, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Accept": "text/event-stream"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        for raw in resp:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if payload == "[DONE]":
                break
            try:
                yield time.perf_counter(), json.loads(payload)
            except json.JSONDecodeError:
                continue


def summarize(values: list[float]) -> dict:
    vals = [float(v) for v in values if v is not None]
    if not vals:
        return {"n": 0}
    out = {"n": len(vals), "median": statistics.median(vals), "min": min(vals), "max": max(vals)}
    if len(vals) >= 4:
        q = statistics.quantiles(vals, n=4)
        out["p25"], out["p75"] = q[0], q[2]
    if len(vals) < 5:
        out["label"] = "insufficient-samples"  # docs/BENCHMARKS.md: no claim from n<5
    return out


def sha256_file(path: str | os.PathLike, chunk: int = 16 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            block = fh.read(chunk)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def host_fingerprint() -> dict:
    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "machine": platform.machine(),
        "harness_version": HARNESS_VERSION,
    }


def load_config(path: str) -> dict:
    cfg = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    required = ["run_label", "base_url", "engine", "model"]
    missing = [k for k in required if k not in cfg]
    if missing:
        raise HarnessError(f"config {path} is missing {missing}")
    for key in ("name", "quant", "sha256"):
        if key not in cfg["model"]:
            raise HarnessError(f"config model block needs '{key}' (record exact identity, docs/BENCHMARKS.md)")
    cfg.setdefault("decoding", {"mode": "conventional"})
    return cfg


def append_ledger(ledger: str | os.PathLike, record: dict) -> None:
    record = dict(record)
    record.setdefault("recorded_utc", utc_now())
    record.setdefault("host", host_fingerprint())
    path = Path(ledger)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, sort_keys=True) + "\n")


def read_ledger(ledger: str | os.PathLike) -> list[dict]:
    path = Path(ledger)
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows
