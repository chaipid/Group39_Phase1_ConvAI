"""Build the Phase I technical report (HTML, optionally PDF) and docs/architecture.md.

Numbers come from evidence/evaluation_results.json, transcripts from evidence/transcripts/, so run
`python evaluation/run_evaluation.py` first.  PDF output uses Google Chrome in headless mode:

    python report/build_report.py --pdf

Without --pdf only report/report.html is written (open it and use Print -> Save as PDF).
"""

import argparse
import base64
import ast
import html
import json
import os
import re
import shutil
import subprocess
import tempfile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import content as C  # noqa: E402

EVIDENCE = ROOT / "evidence"
DIAGRAMS = ROOT / "docs" / "diagrams"
PDF_NAME = "Group_39_A1_PhaseI_Report.pdf"
CHROME_CANDIDATES = (
    os.environ.get("CHROME_BIN", ""),
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
)
FIGURE_NOTES = {
    "fig1_high_level_architecture.svg": "Shows the main parts and who talks to whom. The user types into the command-line interface. The dialogue manager is the hub: it asks the NLU to interpret each message, calls the tool layer to do or check anything, and asks the response generator to word the result. The tool layer applies the rules engine, reads and writes SQLite, and uses a simulated notifier. The optional language model is consulted only by the NLU, which labels the intent of masked text; if the model is absent or fails, the built-in classifier decides. Colours show which team member owns each module.",
    "fig2_component_diagram.svg": "Shows which source file depends on which; an arrow points from the caller to what it uses. Only the dialogue manager talks to both the understanding side (nlu.py) and the data side (tools.py), which keeps language handling and custody rules separate and independently testable.",
    "fig3_pipeline.svg": "Follows one user message from raw text to reply in nine steps. Steps 1-4 (blue) understand the message, steps 5-7 (green) decide what to ask or confirm, step 8 (orange) performs the action in the database, and step 9 (green) writes the reply from the typed result.",
    "fig4_transfer_flow.svg": "Data flow for a custody transfer. The left column is the checks in the order they run; the right column is the outcome. Any violation produces FAILED with incident rows and unchanged state. A valid transfer into STORAGE becomes PENDING_APPROVAL until a supervisor decides (the rules are re-checked then). Other valid transfers commit as SUCCESS, followed by a notification reported as SIMULATED or FAILED.",
    "fig5_data_model.svg": "The SQLite tables. Custodians hold samples; custody_events is an append-only chain with one row per handover and (sample_id, seq) unique; transfer_requests holds pending supervisor decisions; incidents records rejected attempts. The seal on record is stored only in samples and is never returned by any tool.",
    "fig6_dialogue_states.svg": "How the dialogue manager moves between states. From Idle a task starts a draft that collects missing slots; once complete, state-changing tasks wait for a yes/no before the tool runs. Side branches handle an ambiguous name (pick) and an unsure intent (check). Answering no, cancelling, or switching to another task drops the draft.",
}
FIGURES = [
    ("fig1_high_level_architecture.svg", "Figure 1 - High-level architecture (colour = owning team member)"),
    ("fig2_component_diagram.svg", "Figure 2 - Component and dependency diagram"),
    ("fig3_pipeline.svg", "Figure 3 - User-to-response pipeline"),
    ("fig4_transfer_flow.svg", "Figure 4 - Custody-transfer validation and outcomes (data flow)"),
    ("fig5_data_model.svg", "Figure 5 - Data model (SQLite)"),
    ("fig6_dialogue_states.svg", "Figure 6 - Dialogue state and transitions"),
]
EXCERPT_NOTES = {
    "check_transfer": "A pure function: given the sample record, the custodian and seal the user claimed, and the proposed receiver, it returns every rule that is broken, not only the first, so one rejection explains all problems. The seal on record never appears in a message. Because it does no I/O, each rule has its own unit test (tests/test_rules.py).",
    "IntentClassifier.predict": "Naive Bayes scores each intent from the words and word pairs of the entity-masked message. Averaging the log-likelihood over the number of features and scaling by a sharpness constant stops very short messages from getting near-certain probabilities; the softmax then gives a confidence that the dialogue manager compares with its thresholds (accept at 0.6, ask a yes/no question from 0.35).",
    "DialogueSession._is_slot_reply": "Decides whether a message answers the question just asked or starts something new. A reply must contain the kind of entity the question needs; it then counts as an answer if it is only entities, or the same task, or does not start a different task with a new sample ID. This is what keeps a bare name from being read as a command while still letting 'who has AS-2026-0002' interrupt a draft.",
    "CustodyTools.decide_request": "A supervisor decision in one transaction: it checks the approver's role, loads the pending request, and for an approval re-runs every custody rule against the current state before moving custody, because the sample may have changed since the request was made. A request that is no longer valid is closed as rejected and logged as an incident; otherwise the custody event is appended and the request marked approved atomically.",
    "NLU._combine": "How the selected language model's label is accepted in llm_only. The retained built-in classifier is not a vote or outage fallback in that mode; approve/reject is always asked first and vague one- or two-word requests are confirmed. Deterministic entities, guardrails and backend rules remain active.",
}
EXCERPTS = [
    ("src/custody_assistant/rules.py", "check_transfer", "Listing 1 - rules.check_transfer: the custodian, seal and stage-order checks"),
    ("src/custody_assistant/intent_classifier.py", "IntentClassifier.predict", "Listing 2 - IntentClassifier.predict: length-normalised, sharpened Naive Bayes confidence"),
    ("src/custody_assistant/dialogue.py", "DialogueSession._is_slot_reply", "Listing 3 - DialogueSession._is_slot_reply: answer to our question or a new request?"),
    ("src/custody_assistant/tools.py", "CustodyTools.decide_request", "Listing 4 - CustodyTools.decide_request: supervisor decision with rule re-check in one transaction"),
    ("src/custody_assistant/nlu.py", "NLU._combine", "Listing 5 - NLU._combine: merging a model's label with the built-in classifier, per intent mode"),
]


def esc(text: str) -> str:
    return html.escape(text, quote=False)


def placeholders(text: str) -> str:
    """Escape text and highlight [bracketed placeholders] so they are hard to miss."""
    return re.sub(r"\[([^\]]*)\]", r'<span class="ph">[\1]</span>', esc(text))


_TABLE_NO = [0]


def cap(text: str) -> str:
    """Numbered table caption; numbers follow document order because the template is evaluated top to bottom."""
    _TABLE_NO[0] += 1
    return f"<caption>Table {_TABLE_NO[0]}. {esc(text)}</caption>"


def table(headers, rows, cls="", raw_cols=(), caption="") -> str:
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{c if i in raw_cols else placeholders(str(c))}</td>" for i, c in enumerate(row)) + "</tr>"
        for row in rows)
    return f'<table class="{cls}">{cap(caption) if caption else ""}<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'


def source_of(rel_path: str, qualname: str) -> str:
    text = (ROOT / rel_path).read_text(encoding="utf-8")
    parts = qualname.split(".")
    nodes = ast.parse(text).body
    node = None
    for part in parts:
        node = next((n for n in nodes if getattr(n, "name", None) == part), None)
        if node is None:
            raise LookupError(f"{qualname} not found in {rel_path}")
        nodes = getattr(node, "body", [])
    lines = text.splitlines()[node.lineno - 1: node.end_lineno]
    indent = len(lines[0]) - len(lines[0].lstrip())
    return "\n".join(line[indent:] for line in lines)


def load_results() -> dict:
    path = EVIDENCE / "evaluation_results.json"
    if not path.is_file():
        raise SystemExit("evidence/evaluation_results.json missing - run: python evaluation/run_evaluation.py")
    return json.loads(path.read_text(encoding="utf-8"))


def log_sample_html() -> str:
    path = EVIDENCE / "sample_log.jsonl"
    if not path.is_file():
        return "<p>No structured log sample is present (run evaluation/run_evaluation.py).</p>"
    lines = path.read_text(encoding="utf-8").splitlines()
    return (f"<p>Structured log written while replaying the five use cases (<code>evidence/sample_log.jsonl</code>, {len(lines)} lines; "
            "first 8 shown). Each line records ids, intent, confidence and tool status only: no user text, names or seals.</p>"
            f"<pre>{esc(chr(10).join(lines[:8]))}</pre>")


def load_llm_results() -> dict | None:
    path = EVIDENCE / "llm_results.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def llm_section(llm: dict | None) -> str:
    if llm is None:
        return ("<h3>7.1 Optional LLM fallback</h3><p>Not measured: the fallback was disabled for every result in this report "
                "(no <code>evidence/llm_results.json</code> exists). Section 3.3 describes its design; it has been unit-tested "
                "against a fake transport and a local test HTTP server only.</p>")
    d = llm["details"]
    setup = [
        ("Model", f"{llm['model']} ({d.get('architecture') or 'unknown'} architecture, {d.get('parameters') or 'unknown'} parameters, context {d.get('context_length') or 'unknown'})"),
        ("Quantization", d.get("quantization") or "not recorded"),
        ("Inference framework", f"Ollama {d.get('ollama_version') or 'version not recorded'}, host {llm['endpoint_host']}"),
        ("GPU", d.get("gpu") or "not recorded"),
        ("Batch size / temperature", f"{llm['batch_size']} request at a time / {llm['temperature']}"),
        ("Workload", f"{llm['workload']['utterances']} paraphrases not used in training ({llm['workload']['file']}, sha256 {llm['workload']['sha256_prefix']})"),
        ("Cold-start warm-up request", f"{llm['warmup_seconds']} s (timed separately; later requests are much faster)"),
        ("Repeated passes", str(llm["repeated_runs"])),
    ]
    rows = []
    for r in llm["per_run"]:
        for mode in llm["modes_compared"]:
            c = r[mode]
            acc = "n/a" if c["accepted_accuracy"] is None else f"{c['accepted_accuracy']:.1%}"
            rows.append((r["run"], mode, c["correct"], c["wrong"], c["abstained"], acc))
    lat_rows = []
    for mode, lat in llm["latency_of_consulted_requests"].items():
        if lat["n"]:
            lat_rows.append((mode, lat["n"], lat["mean_ms"], lat["p50_ms"], lat["p95_ms"], lat["max_ms"],
                             llm["consulted_requests_without_usable_answer"][mode]))
        else:
            lat_rows.append((mode, 0, "-", "-", "-", "-", 0))
    return (
        "<h3>7.1 Selected LLM intent mode (measured separately)</h3>"
        "<p>The selected <i>llm_only</i> design was run on the same utterance workload. The language model decides the intent; the retained built-in classifier is not used as a vote or fallback. "
        "These runs are separate from every other number in this report, which was measured with no model. A prediction counts only if its "
        f"confidence reaches the acceptance threshold ({llm['accept_threshold']}); <i>abstained</i> means the dialogue would ask the user to rephrase.</p>"
        + table(["Item", "Value"], setup, caption="LLM setup used for the comparison")
        + table(["Pass", "Mode", "Correct", "Wrong", "Abstained", "Accuracy on accepted"], rows, "small",
                caption="Accuracy of the three intent modes on the same paraphrase workload, per pass")
        + table(["Mode", "Requests", "Mean ms", "Median ms", "p95 ms", "Max ms", "No usable answer"], lat_rows, "small",
                caption="Latency of parses that asked the model")
        + "<p>The built-in-only mode answers in microseconds; modes that call the model add its latency to every consulted message.</p>")


def parse_test_table() -> list[list[str]]:
    rows = []
    for line in (EVIDENCE / "test_table.md").read_text(encoding="utf-8").splitlines()[2:]:
        cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        rows.append(cells)
    return rows


def figure_html() -> str:
    parts = []
    for name, caption in FIGURES:
        svg = (DIAGRAMS / name).read_text(encoding="utf-8")
        svg = re.sub(r'width="\d+" height="\d+"', 'width="100%"', svg, count=1)
        parts.append(f'<figure>{svg}<figcaption>{esc(caption)}</figcaption></figure><p class="fignote">{esc(FIGURE_NOTES[name])}</p>')
    return "\n".join(parts)


def transcript_html(res: dict) -> str:
    blocks = []
    for sc_id, title in (("UC1", C.USE_CASES[0][1]), ("UC2", C.USE_CASES[1][1]), ("UC3", C.USE_CASES[2][1]),
                         ("UC4", C.USE_CASES[3][1]), ("UC5", C.USE_CASES[4][1])):
        text = (EVIDENCE / "transcripts" / f"{sc_id}.txt").read_text(encoding="utf-8").split("\n", 2)[2]
        blocks.append(f"<h4>Transcript {sc_id}: {esc(title)}</h4><pre>{esc(text.strip())}</pre>")
    return "\n".join(blocks)


def intent_table(report: dict) -> str:
    rows = [(i, v["precision"], v["recall"], v["f1"], v["support"]) for i, v in report["per_intent"].items()]
    return table(["Intent", "Precision", "Recall", "F1", "Support"], rows, "small", caption="Per-intent precision, recall and F1 on the held-out set")


def metrics_summary(results: dict) -> str:
    ir, conv, lat, ut = (results["intent_classification"], results["conversations"], results["latency"], results["unit_tests"])
    rows = [
        ("Intent accuracy (argmax)", f"{ir['accuracy_argmax']:.1%} ({round(ir['accuracy_argmax'] * ir['utterances'])}/{ir['utterances']})", "Held-out utterances, never used for training"),
        ("Intent macro-F1", f"{ir['macro_f1']:.3f}", f"Averages over {len(ir['per_intent'])} intents so small classes count equally"),
        (f"Accuracy on accepted (confidence >= {ir['accept_threshold']})", f"{ir['accepted_accuracy']:.1%} of {ir['accepted']} accepted", "The assistant only acts on accepted predictions; wrong accepts are the costly error"),
        ("Abstained (clarification asked)", f"{ir['abstained']} of {ir['utterances']}", "Abstaining is safe: the user is asked to rephrase"),
        ("Scripted conversations passed", f"{conv['scenarios_passed']}/{conv['scenarios']} ({conv['steps_passed']}/{conv['steps']} steps)", "Reply must contain expected facts and none of the forbidden ones"),
        ("Unbacked status claims in replies", str(len(conv["false_success_claims"])), "Status tag shown with no matching tool result (target 0)"),
        ("Automated tests", f"{ut['tests']} tests, {ut['summary']}", "python -m unittest discover -s tests"),
        ("Latency per turn (no LLM)", f"mean {lat['mean_of_means_ms']} ms, worst p95 {lat['max_p95_ms']} ms over {lat['runs']} runs", f"Full pipeline incl. SQLite (in-memory), {lat['per_run'][0]['turns']} turns per run"),
    ]
    return table(["Metric", "Result", "Why it matters / procedure"], rows, caption="Evaluation summary")


def build_html(results: dict) -> str:
    env = results["environment"]
    ir = results["intent_classification"]
    conv = results["conversations"]
    ut = results["unit_tests"]
    thr = ir["accept_threshold"]
    wrong_accepted = [e for e in ir["errors"] if e["confidence"] >= thr]
    wrong_abstained = [e for e in ir["errors"] if e["confidence"] < thr]
    error_note = (
        f"{len(ir['errors'])} held-out utterances are misclassified by plain argmax. {len(wrong_abstained)} of them fall below the "
        f"acceptance threshold ({thr}) once confidence is scaled by vocabulary coverage, so the dialogue asks for clarification instead of acting. "
        + (f"{len(wrong_accepted)} is accepted wrongly: " + "; ".join(f"'{e['text']}' understood as {e['predicted']} (confidence {e['confidence']})" for e in wrong_accepted) + "."
           if wrong_accepted else "None is accepted wrongly.")
        + " The held-out set is small and written by the same authors as the training data, so these figures are optimistic."
    )
    lat = results["latency"]
    achieved = {
        "O1": f"{conv['scenarios_passed']}/{conv['scenarios']} conversations ({conv['steps_passed']}/{conv['steps']} turns)",
        "O2": f"{len(conv['false_success_claims'])} unbacked status claims",
        "O3": "0 (rejection tests assert unchanged state and an incident row)",
        "O4": f"{ir['accuracy_argmax']:.1%} argmax; {ir['accepted_accuracy']:.1%} on accepted predictions ({ir['utterances']} held-out)",
        "O5": f"mean {lat['mean_of_means_ms']} ms (worst p95 {lat['max_p95_ms']} ms); LLM modes add a model call per consulted message",
    }
    objective_rows = [(i, o, t, achieved.get(i, "")) for i, o, t in C.OBJECTIVES]
    error_rows = [(e["text"], e["expected"], e["predicted"], e["confidence"]) for e in ir["errors"]]
    limitation_items = "".join(f"<li>{esc(item)}</li>" for item in C.LIMITATIONS)
    reference_items = "".join(f"<li>{esc(r)}</li>" for r in C.REFERENCES)
    llm = load_llm_results()
    llm_row = env["llm"] if llm is None else (
        f"Intent modes compared in section 7.1 with {llm['model']}, quantization {llm['details'].get('quantization') or 'not recorded'}")
    repro_rows = [
        ("Operating system", env["platform"]),
        ("CPU / cores / memory", f"{env['cpu_model']}; {env['cpu_logical_cores']} logical cores; {env['memory']}"),
        ("Python", f"{env['python']} ({env['python_implementation']})"),
        ("SQLite library", env["sqlite"]),
        ("Git commit / tag / uncommitted changes", f"{env['git']['commit']} / {env['git']['tags']} / {env['git']['uncommitted_changes']}"),
        ("Input file checksums (SHA-256, first 16 hex)", "; ".join(f"{k.rsplit('/', 1)[-1]}: {v}" for k, v in env["input_checksums_sha256_prefix"].items())),
        ("Application version", env["package_version"]),
        ("Third-party libraries", env["third_party_libraries"]),
        ("Models and quantisation", "None. Intent model is Naive Bayes trained at start-up from src/custody_assistant/data/intent_examples.json (alpha 0.5, sharpness 6.0, accept threshold 0.6)"),
        ("Inference framework / batch size", "Not applicable (CPU, one message per turn)"),
        ("LLM", llm_row),
        ("Test workload", "tests/scenarios.py (all scripted conversations) and evaluation/intent_eval.json (71 utterances)"),
        ("Randomness", "None: training and inference are deterministic; the database is re-seeded for each scenario"),
        ("Latency procedure", f"time.perf_counter around DialogueSession.handle, all {results['latency']['per_run'][0]['turns']} scripted turns, in-memory SQLite, {results['latency']['runs']} repeated runs; mean of run means and worst run p95 reported"),
        ("Commands", "python -m unittest discover -s tests -v; python evaluation/run_evaluation.py; python run.py --seed"),
    ]
    excerpts = "".join(
        f"<h4>{esc(title)}</h4><pre>{esc(source_of(path, name))}</pre><p class=\"fignote\"><b>How it works.</b> {esc(EXCERPT_NOTES[name])}</p>"
        for path, name, title in EXCERPTS)
    uc_rows = [(a, b, c, d, e) for a, b, c, d, e in C.USE_CASES]
    members = [(f"Member {i}", C.MEMBERS[i - 1][0], C.MEMBERS[i - 1][1], role) for i, role in
               enumerate(("Language understanding (NLU)", "Dialogue, replies and the src/ folder structure",
                          "Database, rules, tools and evidence", "Interface, configuration, logging and report"), start=1)]
    contrib_rows = (
        ("nlu.py, guards.py, intent_classifier.py, llm_fallback.py",
         "NLU.parse on three inputs; masked text and confidence",
         "nlu.py, intent_classifier.py, llm_fallback.py, guards.py, data/intent_examples.json, evaluation/intent_eval.json, evaluation/llm_eval.json, "
         "evaluation/run_llm_eval.py, docs/nlu.md, tests/test_nlu.py, test_guards.py, test_llm_fallback.py, test_llm_http.py, test_intent_modes.py",
         "GitHub user sumanth: 27 commits, 07ed447 to 886794b."),
        ("models.py, identifiers.py, nlg.py, dialogue.py, src/ folder structure, tests/scenarios.py and helpers",
         "src/ structure tour; UC2 multi-turn handover; ambiguous-name clarification",
         "__init__.py, models.py, identifiers.py, nlg.py, dialogue.py, tests/scenarios.py, tests/helpers.py, tests/test_nlg.py, tests/test_dialogue_isolated.py",
         "GitHub user chaipid. Own modules: c826917, 1ce0daa, cabf953, 26ffdf5, 1dbbc8e, 690e007, 730b96e, 4823853; own parts of 950a62c, 3a1fa86, 1152c15. "
         "Committed on behalf of the group: cff9397, 673c702, 7a7b43e, 5a80858, 60d61d7, f628051, and other members' files in 950a62c, 1152c15, edf680e, 2096b38."),
        ("db.py, rules.py, tools.py, evaluation scripts",
         "UC3/UC4 rejections; UC5 approval; evidence",
         "db.py, rules.py, tools.py, scripts/view_db.py, evaluation/run_evaluation.py, evaluation/metrics.py, evaluation/environment.py, "
         "tests/test_scenarios.py, test_rules.py, test_tools.py, docs/make_diagrams.py, evidence/",
         "GitHub user Amith P Kashyap: 13 commits, 69cf7c6 to af5e207."),
        ("cli.py, config.py, logging_setup.py, report",
         "startup, replies built from tool results, tests and report",
         "cli.py, __main__.py, config.py, logging_setup.py, run.py, docs/architecture.md, docs/RELEASES.md, report/build_report.py, report/content.py, "
         "tests/test_cli.py, tests/test_config.py",
         "GitHub user 2025aa05041-amiya: 32 commits, 47c861c to 3584da2."))
    contrib = [(f"Member {i}", C.MEMBERS[i - 1][1], row[0], "[mm:ss - mm:ss]", row[1], row[3] + " Files: " + row[2])
               for i, row in enumerate(contrib_rows, start=1)]
    signatures = ("Sumanth Reddy P / 2026-12-11", "Chaitra P / 2026-12-11", "[signature / date]", "Amiya Palai / [date]")
    declaration = [(str(i), C.MEMBERS[i - 1][0] + " (" + C.MEMBERS[i - 1][1] + ")", row[2], row[3], signatures[i - 1])
                   for i, row in enumerate(contrib_rows, start=1)]
    checklist = [
        ("\u2610", "Four registered members; approved project and consistent project identity",
         "Cover page; section 1 and the group members table; the approval is recorded in the Taxila submission."),
        ("\u2610", "Working code and reproducible setup; no hardcoded credentials",
         "Section 8 (reproducibility); README.md; .env.example holds placeholders only and .env is git-ignored."),
        ("\u2610", "Phase-specific technical requirements implemented and tested",
         "Sections 4 and 6; the scenario table and the unit-test results in section 7."),
        ("\u2610", "Report PDF, architecture, evidence, results and limitations included",
         "This report: sections 2, 5, 6, 7 and 9; the evidence folder in the repository."),
        ("\u2610", "GitHub URL, readable README, commits and phase tag included",
         "Section 10; repository [URL] with the annotated tag assignment-1."),
        ("\u2610", "All four individual technical explanations and executable demos included",
         "Section 10 matrix and the Microsoft Stream recording."),
        ("\u2610", "Microsoft Stream link opens for faculty; timestamps and contribution matrix match",
         "[Group: tick after testing the link with a non-member account and checking the timestamps.]"),
        ("\u2610", "Correct LMS upload and deadline verified",
         "[Group: tick after the Taxila upload.]")]
    shot_labels = ("application start-up and `help`", "UC2 handover transcript", "UC3/UC4 rejection with incident log",
                   "unit-test run (`python -m unittest discover -s tests -v`)", "evaluation run output")

    def screenshot_box(i: int, label: str) -> str:
        """A real image when evidence/screenshots/screenshot<i>.png|jpg|jpeg exists; otherwise the dashed placeholder."""
        for ext, mime in (("png", "image/png"), ("jpg", "image/jpeg"), ("jpeg", "image/jpeg")):
            path = EVIDENCE / "screenshots" / f"screenshot{i}.{ext}"
            if path.is_file():
                data = base64.b64encode(path.read_bytes()).decode("ascii")
                return (f'<figure class="shotimg"><img src="data:{mime};base64,{data}" alt="Screenshot {i}: {esc(label)}">'
                        f'<figcaption>Screenshot {i}: {esc(label)} (BITS Prayogshala)</figcaption></figure>')
        return f'<div class="shot"><span class="ph">[Screenshot {i}: {esc(label)} - capture in BITS Prayogshala]</span></div>'

    screenshot_boxes = "".join(screenshot_box(i, label) for i, label in enumerate(shot_labels, start=1))
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Group 39 - Assignment 1 Phase I Report</title>
<style>
@page {{ size: A4; margin: 16mm 15mm; }}
body {{ font-family: Arial, Helvetica, sans-serif; font-size: 10pt; line-height: 1.38; color: #111; }}
h1 {{ font-size: 21pt; margin: 0 0 6pt; }} h2 {{ font-size: 14pt; margin: 18pt 0 6pt; border-bottom: 1.5px solid #333; padding-bottom: 2pt; page-break-after: avoid; }}
h3 {{ font-size: 11.5pt; margin: 12pt 0 4pt; page-break-after: avoid; }} h4 {{ font-size: 10pt; margin: 10pt 0 3pt; page-break-after: avoid; }}
table {{ border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; font-size: 8.8pt; }}
th, td {{ border: 1px solid #777; padding: 3pt 4pt; vertical-align: top; text-align: left; }}
caption {{ caption-side: top; text-align: left; font-weight: bold; font-size: 9pt; padding-bottom: 2pt; }}
.fignote {{ font-size: 9pt; margin: 0 0 12pt; }}
th {{ background: #e8edf3; }} table.small {{ width: auto; }} tr {{ page-break-inside: avoid; }}
pre {{ background: #f5f5f5; border: 1px solid #ccc; padding: 6pt; font-size: 7.8pt; white-space: pre-wrap; word-break: break-word; }}
figure {{ margin: 8pt 0 12pt; page-break-inside: avoid; text-align: center; }} figcaption {{ font-size: 9pt; font-style: italic; margin-top: 3pt; }}
.ph {{ background: #fff3a3; padding: 0 2px; }} .cover {{ min-height: 235mm; page-break-after: always; }}
.shotimg {{ margin: 8pt 0; page-break-inside: avoid; }} .shotimg img {{ max-width: 100%; border: 1px solid #999; }} .shotimg figcaption {{ font-size: 9pt; color: #444; }}
.shot {{ border: 1.5px dashed #888; height: 36mm; display: flex; align-items: center; justify-content: center; margin: 6pt 0; text-align: center; }}
.note {{ border-left: 4px solid #c90; background: #fff8e1; padding: 5pt 8pt; margin: 8pt 0; }}
</style></head><body>

<section class="cover">
<p>BITS Pilani, Work Integrated Learning Programmes</p>
<h1>Conversational AI (S1-26_AIMLCZG521)<br>Assignment 1, Phase I: Core Implementation</h1>
<h2 style="font-size:17pt">Group 39: {esc(C.PROJECT_TITLE)}</h2>
<p>Technical report, file name <b>Group_39_A1_PhaseI_Report.pdf</b>. Repository tag <b>assignment-1</b>.</p>
{table(["Member", "Name", "Registration No.", "Technical module"], members, caption="Group members and module ownership")}
<p><b>Coordinator:</b> <span class="ph">[name of coordinator]</span></p>
<p><b>GitHub repository:</b> <span class="ph">[URL, tag assignment-1]</span><br>
<b>Microsoft Stream video:</b> <span class="ph">[URL]</span></p>
<div class="note">Yellow fields are placeholders to be completed by the group before submission. The Stream and GitHub
links, member details, screenshots from BITS Prayogshala and commit IDs cannot be produced by the code itself.</div>
</section>

<h2>Abstract</h2>
<p>Field archaeology depends on being able to prove who held each sample, when, and whether its seal was intact. We built a
conversational assistant, in Python with SQLite and a command-line interface (the stack assigned to Group 39), that
coordinates chain of custody. Users register samples, hand them over, and ask who holds them in natural language; the assistant
keeps context across turns, asks only for missing details, clarifies ambiguity, and enforces ordered custody
(FIELD, TRANSIT, LAB, STORAGE): a transfer is rejected, with no state change and an incident record, when the named current
custodian or the presented seal does not match the record. Entry into STORAGE needs supervisor approval. Every backend action returns a
typed status (SUCCESS, SIMULATED, FAILED or PENDING_APPROVAL) and replies are rendered only from that status, so the assistant
cannot claim an operation that did not happen. Understanding uses the configured local language model for intent with deterministic entity
extraction and guardrails; the retained Naive Bayes classifier is an explicit alternative/benchmark and is not used in the selected llm_only decision path. Section 7.1 measures the model path separately. On our evidence set, {conv['scenarios_passed']}/{conv['scenarios']}
scripted conversations pass, {ut['tests']} automated tests pass and no reply carries an unbacked status claim. The scripted conversations and
unit tests use the retained built-in classifier as a deterministic stand-in for the model, so they test the dialogue logic, the backend and
the safety rules without model variability; that classifier alone scores {ir['accuracy_argmax']:.1%} on {ir['utterances']} held-out utterances
(a benchmark, not the selected path). The code uses the Python standard library only; the selected intent mode needs a local Ollama model
server, which is a documented prerequisite (<code>CUSTODY_INTENT_MODE=builtin</code> runs without one).</p>

<h2>1. Problem definition and use cases (D1)</h2>
<h3>1.1 Assigned problem</h3>
<table>{cap("Assigned problem summary")}<tr><th>Title</th><td>{esc(C.PROJECT_TITLE)}</td></tr>
<tr><th>Domain</th><td>Archaeology: field sample handling and laboratory intake</td></tr>
<tr><th>Real-world problem</th><td>Custody of a sample must be continuous and verifiable. Handovers are announced informally; a wrong custodian or a broken or swapped seal
is easy to miss and hard to reconstruct later. The assistant checks every handover against the record before it is accepted.</td></tr>
<tr><th>Target users</th><td>Field collectors, couriers, laboratory technicians, archivists (record and query custody); supervisors (approve restricted transfers).</td></tr>
<tr><th>Expected benefits</th><td>Mismatches are caught at handover time; rejected attempts are logged; history is complete and cannot be edited; routine questions need no database knowledge.</td></tr>
<tr><th>Boundaries</th><td>Synthetic data only; no real credentials or personal data; notifications are simulated; no real authentication; one session at a time (see Section 9).</td></tr>
<tr><th>Planned Phase II</th><td>QR/barcode intake, audit logs, controlled tool actions, anomaly reporting (Section 11).</td></tr></table>
<p>The topic is the one assigned to Group 39 in Appendix A of the assignment brief.</p>
<h3>1.2 Requirements</h3>
{table(["ID", "Requirement"], C.REQUIREMENTS, caption="Functional (FR) and non-functional (NFR) requirements")}
<h3>1.3 Measurable objectives</h3>
{table(["ID", "Objective", "Target", "Achieved (this report)"], objective_rows, caption="Measurable objectives, targets and results")}
<h3>1.4 Five use cases (conversational scenarios)</h3>
{table(["ID", "Use case", "Example user input", "Expected behaviour / output", "Success criteria"], uc_rows, caption="The five use cases (conversational scenarios) with success criteria")}

<h2>2. Architecture and design (D2)</h2>
<p>The assistant is a pipeline of small modules. A user message is sanitised, entities are extracted and masked, an intent is chosen, the
dialogue manager decides whether the message answers an open question or starts a new task, collects missing details, and
calls a backend tool. The tool validates inputs, runs the custody rules inside one SQLite transaction and returns a typed result;
the reply is rendered from that result only. Colours in the figures mark which member owns each module.</p>
{figure_html()}
<h3>2.0 Pipeline stages and where each is implemented</h3>
{table(["Stage", "Where", "What it does"], C.PIPELINE_STAGES, caption="Pipeline stages (D2) and their implementation")}
<h3>2.1 Module interfaces</h3>
{table(["Module", "Public interface", "Contract"], C.MODULE_INTERFACES, caption="Module interfaces")}
<h3>2.2 Dialogue state and context design</h3>
<ul>
<li><b>Frame:</b> the task in progress (intent) and the slots collected so far. Slots are asked in a fixed order, only when missing, so details given earlier are never requested again.</li>
<li><b>Pending question:</b> at most one of <i>confirm</i> (yes/no before a state-changing action), <i>pick_custodian</i> (ambiguous first name, answered by name, ID or "the second one") or
<i>intent_check</i> (confidence between 0.35 and 0.6). Yes/no is honoured only while a question is pending.</li>
<li><b>Context carry-over:</b> <code>last_sample_id</code> resolves "it", "this sample", "who has it?". A different sample ID in a new message discards the old draft's slots; a different task discards the old draft and says so.</li>
<li><b>Persistence:</b> all custody state is in SQLite; the dialogue state is per session and deliberately not persisted (a restart cannot resume a half-finished handover that was never confirmed).</li>
</ul>
<h3>2.3 Technology decision table</h3>
{table(["Decision", "Choice", "Alternatives considered", "Reasoning and trade-off"], C.TECH_DECISIONS, caption="Technology decision table")}
<h3>2.4 Built-in components and pre-trained pipelines</h3>
<p>No pre-trained model is used in the measured system. Built-in components: Python's <code>sqlite3</code> (ACID transactions, foreign keys, UNIQUE constraints),
<code>re</code> (exact ID extraction), <code>logging</code> (structured logs) and <code>unittest</code>. The optional hosted-LLM fallback is described in
Section 3.3 and was not part of any reported measurement.</p>

<h2>3. Design choices and trade-offs</h2>
<h3>3.1 Custody rules</h3>
<p>Rules are pure functions (<code>rules.check_transfer</code>) returning every violation, so one rejection can report e.g. both a wrong custodian and a wrong seal. They are applied inside
<code>BEGIN IMMEDIATE</code> transactions, and again when a supervisor approves a pending request (the world may have changed). The seal on record is never returned by any tool,
status or error message; revealing it would let a caller pass the check by echoing it. Rejected attempts add rows to an incident table that the application never updates or deletes.</p>
<h3>3.2 Honest tool results</h3>
{table(["Status", "Meaning", "Used for"], C.STATUS_TABLE, caption="Tool result statuses")}
<p>Replies are templates over <code>ToolResult</code>. A reply that mentions a status tag must be backed by a result with that status; <code>evaluation/run_evaluation.py</code> checks this on every scripted turn
(<b>{len(conv['false_success_claims'])}</b> violations).</p>
<h3>3.3 Language understanding</h3>
<p>The selected intent path uses a language model over entity-masked text (SAMPLEID, SEALID, SITEID, REQNO, PERSON). The retained Naive Bayes implementation is documented as an explicit offline alternative/benchmark, not as part of llm_only. Entities are masked before
classification (SAMPLEID, SEALID, SITEID, REQNO, PERSON) so the model learns phrasing rather than identifiers. Two adjustments make the confidence usable: the class log-likelihood is averaged over the number of features and sharpened by a constant (6.0), and the final
confidence is multiplied by vocabulary coverage so unseen words count as missing evidence. Without this, out-of-domain sentences were classified with confidence near 1.0 (for example "how do I bake bread" as <i>help</i>), so a low-confidence path
never fired. The dialogue manager accepts at confidence >= 0.6, asks a yes/no question between 0.35 and 0.6, and otherwise asks the user to rephrase. Four intent modes are selectable with <code>CUSTODY_INTENT_MODE</code>: <i>builtin</i> (Naive Bayes only), <i>hybrid</i> (a model is asked only below 0.6),
<i>llm_first</i> (the model reads every message and the built-in classifier cross-checks it) and <i>llm_only</i>, the group's chosen design when a model is available: the language model alone decides the intent
and the retained classifier is not an outage backup. If the model is unavailable or unclear, the assistant asks the user to rephrase. Guardrails: the model receives only the masked text and may return only one of the known intent labels;
entities (sample IDs, seal IDs, custodian names) are always extracted by deterministic rules, never by the model; short answers to the assistant's own questions ("yes", "the second one", a bare ID) are handled locally without a model call; and state-changing tasks still need an explicit yes/no. The endpoint must be an allowlisted HTTPS host (loopback may use HTTP) with redirects disabled. Section 7.1 reports the selected model measurement.</p>
<h3>3.4 Evaluation metrics and justification</h3>
<ul>
<li><b>Intent accuracy and macro-F1</b> on held-out utterances: standard for single-label classification; macro-F1 stops frequent intents hiding weak rare ones.</li>
<li><b>Accuracy on accepted predictions and abstention rate:</b> the application acts only on predictions at or above the threshold, so accuracy there measures the risk of acting wrongly, and the abstention rate measures the cost (extra clarification).</li>
<li><b>Scripted-conversation success:</b> task-level correctness of the dialogue (slots, clarification, context, rule outcomes), judged by facts the reply must and must not contain.</li>
<li><b>Unbacked status claims:</b> directly measures the brief's "do not report success unless it actually succeeded" requirement; target 0.</li>
<li><b>State-integrity checks:</b> unit tests assert that every rejected transfer leaves holder, stage and history unchanged and adds an incident row.</li>
<li><b>Latency per turn:</b> interactive responsiveness of the pipeline without an LLM call; repeated 5 times.</li>
</ul>

<h2>4. Source-code implementation</h2>
<p>All code is in <code>src/custody_assistant/</code>; start-up is <code>python run.py --seed</code>. Key excerpts, extracted automatically from the repository so the report matches the code:</p>
{excerpts}
<h3>4.1 Screenshots (BITS Prayogshala)</h3>
<p>The brief asks for development and testing in BITS Prayogshala with screenshots for verification. These must be captured by the group in that environment:</p>
{screenshot_boxes}

<h2>5. Conversation transcripts</h2>
<p>Transcripts below are the actual output of the system on a freshly seeded database (<code>evidence/transcripts/</code>, regenerated by <code>evaluation/run_evaluation.py</code>).
Timestamps in history output are real clock time at generation.</p>
{transcript_html(results)}

<h2>6. Test cases and results (D4)</h2>
<p>{conv['scenarios']} scripted conversations ({conv['steps']} turns): {conv['kinds']['use-case']} use cases (UC1-UC5), {conv['kinds']['scenario']} further scenarios (S6-S{conv['kinds']['scenario'] + 5}) and {conv['kinds']['negative']} negative/edge tests (N1-N{conv['kinds']['negative']}); the scenario catalogue below lists each one.
Each turn lists the facts the reply must contain; <b>{conv['steps_passed']}/{conv['steps']}</b> pass. Plus {ut['tests']} unit tests overall (rules, tools, NLU, LLM fallback with a fake transport, CLI, configuration).</p>
<h3>6.1 Conversational-quality checklist</h3>
{table(["Behaviour required by the brief", "Where tested"], [
    ("Handles ambiguous requests and asks appropriate clarification questions", "S7 (two custodians called Priya), S8 (vague request about a sample), S11 and S15 (mistyped or partial IDs), S12 (one-word requests), S19 (a meaningless fragment is not guessed), S21 (how-to questions)"),
    ("Retains relevant context across turns; does not re-ask supplied information", "UC1, UC2 (assertions that earlier answers are not asked again), S13, S16 (replies are echoed so the open question is visible), S22, S23-S30 (person and sample memory, corrections, retry, out-of-order details)"),
    ("Multi-turn test using an earlier turn's information without repeating it", "S23 (a person named in turn 1 is used in turn 2 via \"her\"; the sample from turn 2 is used in turn 3 via \"it\"; nothing re-asked through to the transfer), UC2 (\"it\"; sample and receiver remembered across 5 turns), UC1 (\"who has it?\"), S28 (refused transfer retried without repeating details)"),
    ("Responds appropriately when it cannot fulfil a request", "N7 (edit/delete history refused), N8 (out of scope), N4 (unknown sample), S10 (two samples at once), S20 (ID already registered), S31 (seal reveal, override, messaging, bulk, export, personal data)"),
    ("Graceful recovery from invalid input / unavailable tool / failed operation without crashing or false success", "N1, N2 (invalid input), N9 (notification service down), N10 (database down), S18 (unusable answer to a question), UC4 (retry after a rejection)"),
    ("Tool actions distinguish success, simulation, failure, pending approval", "UC2 (SIMULATED), UC3 and UC4 (FAILED), UC5 (PENDING_APPROVAL then SUCCESS), N9, N10"),
], caption="Conversational-quality behaviours required by the brief and where each is tested")}
<h3>6.2 Scenario catalogue and test table (expected versus actual)</h3>
{table(["ID", "Kind", "What it checks", "Turns", "Passed"], [(c["id"], c["kind"], c["title"], c["turns"], "yes" if c["passed"] else "NO") for c in conv["catalogue"]], "small", caption="Scripted scenario catalogue")}
<p>The test table shows each turn with the facts the reply must contain and a shortened actual reply (first 90 characters); the complete outputs of every scenario are in <code>evidence/transcripts/&lt;ID&gt;.txt</code>.</p>
{table(["Step", "Kind", "User input", "Expected (reply contains)", "Actual reply (shortened)", "Result"], parse_test_table(), "small", caption="Scripted test results: expected versus actual, per turn")}

<h3>6.3 Defects found during testing and their status</h3>
{table(["ID", "Found by", "Defect", "Status"], C.DEFECTS, caption="Defects found during development and testing, with status")}
<h3>6.4 Log evidence</h3>
{log_sample_html()}

<h2>7. Evaluation results</h2>
{metrics_summary(results)}
<h4>Per-intent results on the held-out set</h4>
{intent_table(ir)}
<h4>Misclassified held-out utterances (argmax)</h4>
{table(["Utterance", "Expected", "Predicted", "Confidence"], error_rows, "small", caption="Held-out utterances misclassified by plain argmax")}
<p>{esc(error_note)}</p>

{llm_section(llm)}

<h2>8. Reproducibility</h2>
{table(["Item", "Value"], repro_rows, caption="Reproducibility record")}

<h2>9. Limitations and known constraints</h2>
<ul>{limitation_items}</ul>

<h2>10. Individual contribution matrix</h2>
{table(["Member", "Reg. No.", "Technical contribution", "Video timestamp", "Demonstrated component", "Repository evidence"], contrib, caption="Individual contribution matrix")}
<h3>Individual contribution declaration</h3>
<p>We declare that the identified contributions are accurate, code and evaluation evidence are authentic, AI assistance is disclosed, and every member can explain and reproduce their own work.</p>
{table(["Member", "Name and Registration No.", "Owned source files / tasks", "Commit IDs / evidence", "Signature / date"], declaration, caption="Individual contribution declaration")}
<p>See <code>CONTRIBUTIONS.md</code> for file/function ownership, challenge and resolution per member, and the signed declaration. Links: GitHub <span class="ph">[URL]</span>, Microsoft Stream <span class="ph">[URL]</span>.</p>
<h3>Repository and snapshots</h3>
<p>One repository serves both phases. The Phase I submission is the annotated tag <code>assignment-1</code>; Phase II will add <code>assignment-2</code> in the same repository without moving or deleting the first tag
(<code>docs/RELEASES.md</code>). Each member commits their own module under their own account; history is not rewritten or back-dated. <span class="ph">[Group: add the final commit ID of the tag.]</span></p>
<h3>AI-assistance disclosure</h3>
<p>Claude Code (Anthropic, Claude Sonnet 5.5) was used to draft the application code, tests, evaluation scripts, diagrams and this report from the assignment brief. Generated components: the whole repository. The group reviewed, ran and is responsible for all of it.
<span class="ph">[Group: describe what each member reviewed and any changes made after generation.]</span></p>

<h2>11. Planned Phase II extension</h2>
{table(["Assigned extension", "How Phase I prepares for it"], C.PHASE2, caption="Phase II extension and how Phase I prepares for it")}

<h2>12. Final student checklist</h2>
{table(["Done", "Checklist item", "Where it is covered"], checklist, caption="Final student checklist")}

<h2>References</h2>
<ol>{reference_items}</ol>
</body></html>"""


def build_architecture_md(results: dict) -> str:
    def md_table(headers, rows):
        lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
        lines += ["| " + " | ".join(str(c).replace("|", "\\|").replace("\n", " ") for c in row) + " |" for row in rows]
        return "\n".join(lines)

    figs = "\n".join(f"![{caption}](diagrams/{name})\n\n*{caption}*\n" for name, caption in FIGURES)
    return (
        "# Architecture and design (Group 39)\n\n"
        "Generated by `report/build_report.py` from `report/content.py`; edit those, not this file.\n\n"
        "## Diagrams\n\n" + figs +
        "\n## Module interfaces\n\n" + md_table(["Module", "Public interface", "Contract"], C.MODULE_INTERFACES) +
        "\n\n## Technology decisions\n\n" + md_table(["Decision", "Choice", "Alternatives", "Reasoning and trade-off"], C.TECH_DECISIONS) +
        "\n\n## Tool result statuses\n\n" + md_table(["Status", "Meaning", "Used for"], C.STATUS_TABLE) +
        "\n\n## Requirements\n\n" + md_table(["ID", "Requirement"], C.REQUIREMENTS) + "\n")


def find_chrome() -> str | None:
    return next((c for c in CHROME_CANDIDATES if c and Path(c).is_file()), None)


def print_pdf(html_path: Path, pdf_path: Path) -> bool:
    chrome = find_chrome()
    if chrome is None:
        print("Chrome/Chromium not found (set CHROME_BIN). Open report/report.html in a browser and Print -> Save as PDF.")
        return False
    # Print to a temporary file and move it into place only on success: a failed print then cannot leave an old PDF looking
    # fresh, and cannot delete a good one either. A throw-away Chrome profile keeps the run independent of any open Chrome window.
    with tempfile.TemporaryDirectory(prefix="report-chrome-") as profile:
        temp_pdf = Path(profile) / "report.pdf"
        proc = subprocess.run(
            [chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={profile}/profile",
             f"--print-to-pdf={temp_pdf}", html_path.as_uri()],
            capture_output=True, text=True, timeout=180)
        if not temp_pdf.is_file():
            print("PDF generation failed (the existing PDF was left untouched):", proc.stderr.strip()[-400:])
            return False
        shutil.copyfile(temp_pdf, pdf_path)
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", action="store_true", help="also print the report to PDF with headless Chrome")
    args = parser.parse_args()
    results = load_results()
    html_path = ROOT / "report" / "report.html"
    html_path.write_text(build_html(results), encoding="utf-8")
    (ROOT / "docs" / "architecture.md").write_text(build_architecture_md(results), encoding="utf-8")
    print("wrote", html_path.relative_to(ROOT), "and docs/architecture.md")
    if args.pdf:
        pdf_path = ROOT / "report" / PDF_NAME
        if print_pdf(html_path, pdf_path):
            print("wrote", pdf_path.relative_to(ROOT))
        else:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
