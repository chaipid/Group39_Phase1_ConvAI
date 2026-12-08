"""Capture the machine and input details needed to reproduce an evaluation run.

Everything is best-effort: a value that cannot be determined is reported as "unavailable"
rather than failing the evaluation, because the point is to record what *can* be known.
"""

import hashlib
import os
import platform
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UNAVAILABLE = "unavailable"
# Files whose content determines the reported numbers.
TRACKED_INPUTS = (
    "src/custody_assistant/data/intent_examples.json",
    "evaluation/intent_eval.json",
    "tests/scenarios.py",
    "src/custody_assistant/intent_classifier.py",
    "src/custody_assistant/nlu.py",
    "src/custody_assistant/dialogue.py",
    "src/custody_assistant/rules.py",
    "src/custody_assistant/tools.py",
)


def run_command(cmd: list[str]) -> str | None:
    """Return the command's stripped stdout (possibly empty), or None if it could not be run."""
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=10, cwd=ROOT, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip()


def cpu_model() -> str:
    if sys.platform == "darwin":
        return run_command(["sysctl", "-n", "machdep.cpu.brand_string"]) or UNAVAILABLE
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        match = re.search(r"model name\s*:\s*(.+)", cpuinfo.read_text(errors="replace"))
        if match:
            return match.group(1).strip()
    return platform.processor() or UNAVAILABLE


def memory_gib() -> str:
    if sys.platform == "darwin":
        raw = run_command(["sysctl", "-n", "hw.memsize"]) or ""
        return f"{int(raw) / 2**30:.1f} GiB" if raw.isdigit() else UNAVAILABLE
    meminfo = Path("/proc/meminfo")
    if meminfo.is_file():
        match = re.search(r"MemTotal:\s+(\d+) kB", meminfo.read_text(errors="replace"))
        if match:
            return f"{int(match.group(1)) / 2**20:.1f} GiB"
    return UNAVAILABLE


def git_state() -> dict:
    commit = run_command(["git", "rev-parse", "HEAD"])
    if not commit:
        return {"commit": "not a git repository (or git unavailable)", "tags": UNAVAILABLE, "uncommitted_changes": UNAVAILABLE}
    status = run_command(["git", "status", "--porcelain"])
    tags = run_command(["git", "tag", "--points-at", "HEAD"])
    return {
        "commit": commit,
        "tags": tags or "none",
        "uncommitted_changes": UNAVAILABLE if status is None else ("yes" if status else "no"),
    }


def input_checksums() -> dict:
    sums = {}
    for rel in TRACKED_INPUTS:
        path = ROOT / rel
        sums[rel] = hashlib.sha256(path.read_bytes()).hexdigest()[:16] if path.is_file() else UNAVAILABLE
    return sums


def capture_environment() -> dict:
    return {
        "python": sys.version.split()[0],
        "python_implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "cpu_model": cpu_model(),
        "cpu_logical_cores": os.cpu_count() or UNAVAILABLE,
        "memory": memory_gib(),
        "sqlite": sqlite3.sqlite_version,
        "git": git_state(),
        "input_checksums_sha256_prefix": input_checksums(),
    }
