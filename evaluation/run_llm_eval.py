"""Measure the selected conversational intent mode (llm_only), optionally against the other modes.

Needs a configured model (see .env.example: CUSTODY_LLM_BASE_URL, CUSTODY_LLM_MODEL,
CUSTODY_LLM_ALLOWED_HOSTS).  Run it after the model server is up:

    python evaluation/run_llm_eval.py                     # llm_only; writes evidence/llm_results.json
    python evaluation/run_llm_eval.py --modes all         # builtin, hybrid, llm_first and llm_only side by side

Procedure: one warm-up request (timed separately because a cold local model can take over a
minute), then N repeated passes over evaluation/llm_eval.json (paraphrases the Naive Bayes
model was not trained on).  Each utterance is parsed once per mode; a prediction counts only
if its confidence reaches the dialogue's acceptance threshold.  Latency is reported only for
parses that actually asked the model.  Every utterance that was not answered correctly is listed per mode
(from the last pass) with what was predicted, so a reader can see *which* messages were abstained on or missed.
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
ALL_MODES = ("builtin", "hybrid", "llm_first", "llm_only")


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


def evaluate(nlus: dict, workload: list[dict], custodians: list, runs: int) -> dict:
    """Parse every utterance once per mode per pass. Returns per-pass counts, latencies and the misses of the last pass.

    Kept free of I/O and settings so it can be tested with a fake model.
    """
    model_modes = [m for m in nlus if m != "builtin"]
    latencies = {m: [] for m in model_modes}
    unusable = {m: 0 for m in model_modes}
    per_run, misses = [], {}
    for run in range(runs):
        outcomes = {mode: [] for mode in nlus}
        consulted = {m: 0 for m in model_modes}
        misses = {mode: [] for mode in nlus}   # only the last pass is kept: with temperature 0 the passes agree
        for item in workload:
            for mode, nlu in nlus.items():
                began = time.perf_counter()
                parse = nlu.parse(item["text"], custodians)
                elapsed = (time.perf_counter() - began) * 1000
                result = outcome(parse, item["intent"])
                outcomes[mode].append(result)
                if result != "correct":
                    misses[mode].append({"text": item["text"], "expected": item["intent"], "outcome": result,
                                         "predicted": parse.intent, "confidence": round(parse.confidence, 3),
                                         "decided_by": parse.source})
                if mode in consulted and parse.llm_attempted:
                    consulted[mode] += 1
                    latencies[mode].append(elapsed)
                    unusable[mode] += parse.source == "nb"  # model unreachable or answered off-list
        per_run.append({"run": run + 1, **{mode: summarise(o) for mode, o in outcomes.items()}, "llm_consulted": consulted})
    return {"per_run": per_run, "latencies": latencies, "unusable": unusable, "misses": misses}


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
    parser.add_argument("--modes", default="llm_only",
                        help="comma-separated intent modes to compare, or 'all' (default: llm_only, the selected design)")
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be at least 1")
    modes = list(ALL_MODES) if args.modes.strip() == "all" else [m.strip() for m in args.modes.split(",") if m.strip()]
    unknown = [m for m in modes if m not in ALL_MODES]
    if not modes or unknown:
        parser.error(f"--modes must be 'all' or a comma-separated subset of {', '.join(ALL_MODES)}")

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
    nlus = {mode: NLU.from_examples(llm, mode=mode) for mode in modes}
    labels = next(iter(nlus.values())).intents

    start = time.perf_counter()
    warm_label = warm_llm.classify("PERSON has SAMPLEID", labels)
    warmup_seconds = round(time.perf_counter() - start, 2)
    print(f"warm-up request: {warmup_seconds}s, answered {warm_label!r}")

    measured = evaluate(nlus, workload, custodians, args.runs)
    runs = measured["per_run"]
    for r in runs:
        print(f"run {r['run']}: " + "  ".join(f"{m} {r[m]}" for m in nlus))
    for mode, missed in measured["misses"].items():
        for miss in missed:
            print(f"  {mode} {miss['outcome']}: {miss['text']!r} -> {miss['predicted']} ({miss['confidence']})")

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
        "latency_of_consulted_requests": {mode: stats_ms(v) for mode, v in measured["latencies"].items()},
        "consulted_requests_without_usable_answer": measured["unusable"],
        "not_correct_in_last_run": measured["misses"],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("wrote", args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
