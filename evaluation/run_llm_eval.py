"""Measure the selected conversational intent mode: llm_only.

Needs a configured model (see .env.example: CUSTODY_LLM_BASE_URL, CUSTODY_LLM_MODEL,
CUSTODY_LLM_ALLOWED_HOSTS).  Run it after the model server is up:

    python evaluation/run_llm_eval.py            # writes evidence/llm_results.json

Procedure: one warm-up request (timed separately because a cold local model can take over a
minute), then N repeated passes over evaluation/llm_eval.json (paraphrases the Naive Bayes
model was not trained on).  Each utterance is parsed once per mode; a prediction counts only
if its confidence reaches the dialogue's acceptance threshold.  Latency is reported only for
parses that actually asked the model.
"""

import argparse
import dataclasses
import hashlib
import json
import re
import statistics
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "evaluation"))

import helpers  # noqa: E402  (also puts src/ on sys.path)
from environment import run_command  # noqa: E402
from custody_assistant.config import ConfigError, load_settings  # noqa: E402
from custody_assistant.dialogue import ACCEPT_CONFIDENCE  # noqa: E402
from custody_assistant.llm_fallback import LLMFallback  # noqa: E402
from custody_assistant.nlu import NLU  # noqa: E402

WORKLOAD = ROOT / "evaluation" / "llm_eval.json"
WARMUP_TIMEOUT_SECONDS = 300.0
MEASURE_TIMEOUT_FLOOR_SECONDS = 60.0


def outcome(parse, truth: str) -> str:
    if parse.confidence < ACCEPT_CONFIDENCE:
        return "abstained"
    return "correct" if parse.intent == truth else "wrong"


def summarise(outcomes: list[str]) -> dict:
    counts = {k: outcomes.count(k) for k in ("correct", "wrong", "abstained")}
    accepted = counts["correct"] + counts["wrong"]
    counts["accepted_accuracy"] = round(counts["correct"] / accepted, 4) if accepted else None
    return counts


def stats_ms(samples: list[float]) -> dict:
    if not samples:
        return {"n": 0}
    ordered = sorted(samples)
    return {"n": len(samples), "mean_ms": round(statistics.mean(samples), 1),
            "p50_ms": round(statistics.median(samples), 1),
            "p95_ms": round(ordered[int(0.95 * (len(ordered) - 1))], 1), "max_ms": round(ordered[-1], 1)}


def model_details(model: str) -> dict:
    """Best-effort facts about a local Ollama model and the GPU (None when not discoverable)."""
    shown = run_command(["ollama", "show", model]) or ""

    def field(name: str):
        match = re.search(rf"^\s*{name}\s+(\S+)", shown, re.MULTILINE)
        return match.group(1) if match else None

    gpu = run_command(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"])
    return {"ollama_version": run_command(["ollama", "--version"]), "architecture": field("architecture"),
            "parameters": field("parameters"), "quantization": field("quantization"),
            "context_length": field("context length"), "gpu": gpu or None}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--runs", type=int, default=3, help="repeated passes over the workload (default 3)")
    parser.add_argument("--out", type=Path, default=ROOT / "evidence" / "llm_results.json")
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be at least 1")

    try:
        settings = load_settings()
        if not settings.llm_enabled:
            print("LLM not configured: set CUSTODY_LLM_BASE_URL, CUSTODY_LLM_MODEL and CUSTODY_LLM_ALLOWED_HOSTS "
                  "(see .env.example).", file=sys.stderr)
            return 2
        warm_llm = LLMFallback(dataclasses.replace(settings, llm_timeout_seconds=WARMUP_TIMEOUT_SECONDS))
        llm = LLMFallback(dataclasses.replace(
            settings, llm_timeout_seconds=max(settings.llm_timeout_seconds, MEASURE_TIMEOUT_FLOOR_SECONDS)))
    except ConfigError as exc:
        print(f"configuration error: {exc}", file=sys.stderr)
        return 2

    workload = json.loads(WORKLOAD.read_text(encoding="utf-8"))
    conn, tools = helpers.make_tools()
    custodians = tools.custodian_directory().data["custodians"]
    conn.close()
    nlus = {
        "llm_only": NLU.from_examples(llm, mode="llm_only"),
    }
    labels = next(iter(nlus.values())).intents

    start = time.perf_counter()
    warm_label = warm_llm.classify("PERSON has SAMPLEID", labels)
    warmup_seconds = round(time.perf_counter() - start, 2)
    print(f"warm-up request: {warmup_seconds}s, answered {warm_label!r}")

    runs = []
    model_modes = [m for m in nlus if m != "builtin"]
    latencies = {m: [] for m in model_modes}
    unusable = {m: 0 for m in model_modes}
    for run in range(args.runs):
        outcomes = {mode: [] for mode in nlus}
        consulted = {m: 0 for m in model_modes}
        for item in workload:
            for mode, nlu in nlus.items():
                began = time.perf_counter()
                parse = nlu.parse(item["text"], custodians)
                elapsed = (time.perf_counter() - began) * 1000
                outcomes[mode].append(outcome(parse, item["intent"]))
                if parse.llm_attempted:
                    consulted[mode] += 1
                    latencies[mode].append(elapsed)
                    unusable[mode] += parse.source == "nb"  # model unreachable or answered off-list
        runs.append({"run": run + 1, **{mode: summarise(o) for mode, o in outcomes.items()}, "llm_consulted": consulted})
        print(f"run {run + 1}: " + "  ".join(f"{m} {runs[-1][m]}" for m in nlus))

    results = {
        "model": settings.llm_model,
        "endpoint_host": urlparse(settings.llm_base_url).hostname,
        "request_timeout_seconds": max(settings.llm_timeout_seconds, MEASURE_TIMEOUT_FLOOR_SECONDS),
        "details": model_details(settings.llm_model),
        "workload": {"file": "evaluation/llm_eval.json", "utterances": len(workload),
                     "sha256_prefix": hashlib.sha256(WORKLOAD.read_bytes()).hexdigest()[:16]},
        "accept_threshold": ACCEPT_CONFIDENCE,
        "modes_compared": list(nlus),
        "batch_size": 1,
        "temperature": 0,
        "warmup_seconds": warmup_seconds,
        "repeated_runs": args.runs,
        "per_run": runs,
        "latency_of_consulted_requests": {mode: stats_ms(v) for mode, v in latencies.items()},
        "consulted_requests_without_usable_answer": unusable,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("wrote", args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
