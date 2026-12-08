"""Generate the Phase I evidence: transcripts, test table, metrics, reproducibility record.

Usage (from the repository root):  python evaluation/run_evaluation.py
Outputs go to evidence/ and are overwritten on each run.
"""

import json
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "evaluation"))

import helpers  # noqa: E402  (also puts src/ on sys.path)
import metrics  # noqa: E402
from environment import capture_environment  # noqa: E402
from scenarios import SCENARIOS  # noqa: E402
from custody_assistant import __version__  # noqa: E402
from custody_assistant.nlu import NLU  # noqa: E402

EVIDENCE = ROOT / "evidence"
LATENCY_RUNS = 5
STATUS_TAGS = ("SUCCESS", "SIMULATED", "FAILED", "PENDING_APPROVAL")


def format_exchange(user: str, bot: str) -> str:
    return f"you> {user}\nbot> " + bot.replace("\n", "\n     ")


def short(text: str, limit: int = 90) -> str:
    one_line = " / ".join(text.split("\n"))
    return one_line if len(one_line) <= limit else one_line[: limit - 3] + "..."


def table_cell(text: str) -> str:
    return short(text).replace("|", "\\|")


def false_success_claims(reply) -> list[str]:
    """Status tags printed in a reply that no tool result of that status backs up."""
    shown = set(re.findall(r"\[(SUCCESS|SIMULATED|FAILED|PENDING_APPROVAL)\]", reply.text))
    backed = {r.status.value for r in reply.results}
    for r in reply.results:
        note = r.data.get("notification") if isinstance(r.data, dict) else None
        if note:
            backed.add(note["status"])
    return sorted(shown - backed)


def run_conversations() -> dict:
    (EVIDENCE / "transcripts").mkdir(parents=True, exist_ok=True)
    rows, per_scenario, false_claims, step_count = [], {}, [], 0
    use_case_text = []
    for sc in SCENARIOS:
        replayed = helpers.replay(sc)
        lines = [f"# {sc.sid}: {sc.title}", ""]
        scenario_ok = True
        for i, (step, reply, problems) in enumerate(replayed, start=1):
            step_count += 1
            ok = not problems
            scenario_ok &= ok
            lines.append(format_exchange(step.user, reply.text))
            claims = false_success_claims(reply)
            if claims:
                false_claims.append((sc.sid, i, claims))
            rows.append(f"| {sc.sid}.{i} | {sc.kind} | {table_cell(step.user)} | "
                        f"{table_cell('; '.join(step.expect) or '-')} | {table_cell(reply.text)} | "
                        f"{'PASS' if ok else 'FAIL: ' + ', '.join(problems)} |")
        per_scenario[sc.sid] = scenario_ok
        text = "\n".join(lines) + "\n"
        (EVIDENCE / "transcripts" / f"{sc.sid}.txt").write_text(text, encoding="utf-8")
        if sc.kind == "use-case":
            use_case_text.append(text)
    (EVIDENCE / "transcripts" / "all_use_case_transcripts.txt").write_text("\n".join(use_case_text), encoding="utf-8")
    # One script covering UC1-UC5 on a single seeded database, for the screen-recorded demo.
    demo = ["# Replay: python run.py --db demo.db --seed --script evidence/demo_script.txt"]
    for sc in SCENARIOS:
        if sc.kind == "use-case":
            demo += [f"# {sc.sid}: {sc.title}"] + [step.user for step in sc.steps]
    (EVIDENCE / "demo_script.txt").write_text("\n".join(demo) + "\n", encoding="utf-8")
    header = ("| Step | Kind | User input | Expected (reply contains) | Actual reply | Result |\n"
              "|---|---|---|---|---|---|\n")
    (EVIDENCE / "test_table.md").write_text(header + "\n".join(rows) + "\n", encoding="utf-8")
    kinds = {k: sum(sc.kind == k for sc in SCENARIOS) for k in ("use-case", "scenario", "negative")}
    catalogue = [{"id": sc.sid, "kind": sc.kind, "title": sc.title, "turns": len(sc.steps), "passed": per_scenario[sc.sid]} for sc in SCENARIOS]
    return {"kinds": kinds, "catalogue": catalogue,
            "scenarios": len(SCENARIOS), "scenarios_passed": sum(per_scenario.values()), "steps": step_count,
            "steps_passed": sum(r.endswith("| PASS |") for r in rows), "per_scenario": per_scenario,
            "false_success_claims": false_claims}


def measure_latency() -> dict:
    """Per-turn latency of the full pipeline (NLU + dialogue + SQLite), repeated runs, in-memory DB."""
    runs = []
    for _ in range(LATENCY_RUNS):
        samples = []
        for sc in SCENARIOS:
            session, conn = helpers.session_for(sc)
            for step in sc.steps:
                start = time.perf_counter()
                session.handle(step.user)
                samples.append((time.perf_counter() - start) * 1000)
            conn.close()
        ordered = sorted(samples)
        runs.append({"turns": len(samples), "mean_ms": statistics.mean(samples),
                     "p50_ms": statistics.median(samples), "p95_ms": ordered[int(0.95 * (len(ordered) - 1))]})
    return {"runs": LATENCY_RUNS, "per_run": [{k: round(v, 3) for k, v in r.items()} for r in runs],
            "mean_of_means_ms": round(statistics.mean(r["mean_ms"] for r in runs), 3),
            "max_p95_ms": round(max(r["p95_ms"] for r in runs), 3)}


def write_sample_log() -> int:
    """Replay the use-case script through the real CLI so a genuine structured log lands in evidence/."""
    import os
    import tempfile

    target = EVIDENCE / "sample_log.jsonl"
    target.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "CUSTODY_LOG_PATH": str(target), "CUSTODY_DB_PATH": str(Path(tmp) / "demo.db")}
        for key in ("CUSTODY_LLM_BASE_URL", "CUSTODY_LLM_MODEL"):
            env.pop(key, None)  # the sample log documents the built-in pipeline
        subprocess.run([sys.executable, str(ROOT / "run.py"), "--seed", "--script", str(EVIDENCE / "demo_script.txt")],
                       cwd=ROOT, env=env, capture_output=True, text=True, check=True)
    return len(target.read_text(encoding="utf-8").splitlines())


def run_unit_tests() -> dict:
    proc = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
                          cwd=ROOT, capture_output=True, text=True)
    output = proc.stdout + proc.stderr
    (EVIDENCE / "unittest_output.txt").write_text(output, encoding="utf-8")
    ran = re.search(r"Ran (\d+) tests? in ([\d.]+)s", output)
    return {"returncode": proc.returncode, "tests": int(ran.group(1)) if ran else None,
            "summary": output.strip().splitlines()[-1] if output.strip() else ""}


def main() -> int:
    EVIDENCE.mkdir(exist_ok=True)
    conn, tools = helpers.make_tools()
    custodians = tools.custodian_directory().data["custodians"]
    conn.close()
    intent_report = metrics.evaluate_intents(NLU.from_examples(), custodians, metrics.load_eval_set())
    conversations = run_conversations()
    results = {
        "environment": {**capture_environment(), "package_version": __version__,
                        "third_party_libraries": "none (standard library only)",
                        "llm": "not used in these measurements (rule/NB pipeline only)"},
        "intent_classification": intent_report,
        "conversations": conversations,
        "latency": measure_latency(),
        "sample_log_lines": write_sample_log(),
        "unit_tests": run_unit_tests(),
    }
    (EVIDENCE / "evaluation_results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in results.items() if k != "intent_classification"}, indent=2))
    print("intent accuracy:", intent_report["accuracy_argmax"], "accepted accuracy:", intent_report["accepted_accuracy"],
          "abstained:", intent_report["abstained"], "/", intent_report["utterances"])
    failed = conversations["steps_passed"] != conversations["steps"] or conversations["false_success_claims"]
    return 1 if failed or results["unit_tests"]["returncode"] else 0


if __name__ == "__main__":
    sys.exit(main())
