# Group 39 — Archaeological Field-Sample Chain-of-Custody Coordinator

BITS Pilani WILP · Conversational AI (S1-26_AIMLCZG521) · Assignment 1, Phase I (core implementation)

A conversational assistant for tracking custody of archaeological field samples. Users talk to it in
plain English; it keeps multi-turn context, asks for whatever is missing, and **enforces ordered custody
transfers**: a transfer is rejected when the named current custodian or the presented seal does not match
the record. Every backend action is labelled `SUCCESS`, `SIMULATED`, `FAILED` or `PENDING_APPROVAL`, and the
assistant never claims more than the label says.

Assigned stack (Appendix A): Python · CLI · SQLite. Phase II extension (not in this phase): QR/barcode
intake, audit logs, controlled tool actions, anomaly reporting.

## Quick start

The chosen conversational design is `llm_only`: a configured language model handles intent understanding. The built-in classifier remains in the repository as an explicit alternative/benchmark implementation, but it is not consulted or used as a fallback in `llm_only`. The model is required for the chosen mode; use `CUSTODY_INTENT_MODE=builtin` only when deliberately running the offline alternative.

Prerequisites: Python 3.10 or newer (developed and tested on 3.14.7). **No third-party packages** — standard library only.

```bash
python run.py --seed          # first run: creates data/custody.db with SYNTHETIC demo data, starts the chat
python run.py                 # later runs reuse the same database
```

Other ways to run it:

```bash
python run.py --once "who has AS-2026-0001?"                         # single message
python run.py --db demo.db --seed --script evidence/demo_script.txt   # replay the 5 use cases (for the video)
python -m unittest discover -s tests -v                              # 190 automated tests
python evaluation/run_evaluation.py                                  # regenerates everything in evidence/
python docs/make_diagrams.py                                         # regenerates docs/diagrams/*.svg
python report/build_report.py --pdf                                  # builds the report (PDF needs Google Chrome)
```

Start fresh at any time by deleting `data/custody.db` and running with `--seed` again.

## Try it

```
you> I want to transfer AS-2026-0001 to Ben Okafor
bot> Who is the current custodian handing the sample over?
you> Anna Rossi
bot> What seal ID is on the container right now (format SL-12345)?
you> SL-10001
bot> Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Ben Okafor (C-003), presenting seal SL-10001. Reply 'yes' ...
you> yes
bot> [SUCCESS] Custody of AS-2026-0001 recorded: it is now held by Ben Okafor (TRANSIT).
       Receiver notification [SIMULATED]: Notification to Ben Okafor was simulated; no message was actually sent.
```

Demo data (synthetic): custodians `C-001 Anna Rossi` and `C-002 Ravi Menon` (collectors), `C-003 Ben Okafor` and
`C-007 Carla Gomez` (couriers), `C-004 Priya Nair` (lab), `C-005 Priya Shah` (archivist), `C-006 Meera Rao`
(supervisor); samples `AS-2026-0001` … `0004`. Say `help` in the chat for the command list.

## How custody rules work

* Stages are strictly ordered **FIELD → TRANSIT → LAB → STORAGE**; the receiver's role decides the stage.
* The caller must name the *current* custodian and read the *current* seal; either mismatch rejects the transfer,
  changes nothing, and writes an incident row. The seal on record is never shown back to anyone.
* Entering STORAGE needs a supervisor decision (`PENDING_APPROVAL` → `approve request N as <supervisor>`).
* The custody chain and incident log are append-only; the assistant refuses to edit or delete them.

## Architecture (see `docs/architecture.md` and the report for diagrams)

```
you -> cli.py -> dialogue.py -> nlu.py (+ intent_classifier.py, optional llm_fallback.py)
                     |  \-> nlg.py (replies built only from ToolResult.status)
                     \-> tools.py -> rules.py (pure checks) -> db.py / SQLite
```

| Module | Purpose |
|---|---|
| `nlu.py` | input sanitising, entity extraction, masking, local replies, guardrails, and LLM intent routing |
| `intent_classifier.py` | retained Naive Bayes alternative/benchmark; not used to decide intent in the chosen `llm_only` mode |
| `llm_fallback.py` | LLM intent client; masked text only, fixed label allowlist, host allowlist |
| `dialogue.py` | multi-turn state: task frame + slots, clarification, confirmation, context carry-over |
| `nlg.py` | response text from typed tool results |
| `tools.py`, `rules.py`, `db.py`, `models.py` | backend actions, transfer rules, SQLite schema/seed, shared types |
| `cli.py`, `config.py`, `logging_setup.py` | interface, settings, JSON logging |

## Configuration

Copy `.env.example` to `.env` (never commit `.env`). Everything is optional.
`CUSTODY_NOTIFY_MODE=unavailable` makes the (simulated) notification service fail, to exercise failure handling.
To use a language model for intent understanding set `CUSTODY_LLM_BASE_URL`, `CUSTODY_LLM_MODEL`,
`CUSTODY_LLM_ALLOWED_HOSTS` (and `CUSTODY_LLM_API_KEY` for hosted services). A cold local model such as Ollama may also need
`CUSTODY_LLM_TIMEOUT_SECONDS=120`. `CUSTODY_INTENT_MODE` picks how the model is used (default `llm_only`):

| Mode | Behaviour |
|---|---|
| `builtin` | Naive Bayes only; never calls a model |
| `hybrid` | model asked only when the built-in classifier is unsure (confidence < 0.6) |
| `llm_first` | model reads every free-text message and the built-in classifier cross-checks it (a confident built-in task is not overridden by a refusal label; a disputed approve/reject makes the assistant ask first) |
| `llm_only` | chosen project mode: the model alone decides intent. The classifier is not a fallback or cross-check; model failure/unclear output causes clarification. Approve/reject is always confirmed first. |

Without a configured model, explicit `builtin` mode remains available offline. In the chosen `llm_only` mode, an unavailable model produces clarification rather than a classifier decision. IDs, seal numbers and names are
never taken from the model. `python evaluation/run_llm_eval.py` measures the chosen mode against a real running model; until
you run it, the LLM modes are verified only with a fake model and a local test server.

### Optional: a local model with Ollama (for example in BITS Prayogshala)

```bash
curl -fsSL https://ollama.com/install.sh | sh          # only where installing software is allowed
ollama serve > /tmp/ollama.log 2>&1 &
ollama pull llama3.2:3b
ollama run llama3.2:3b "Reply with the single word: ready"      # warm-up: the first request can take over a minute
```
Then put these lines in `.env` and run `python3 run.py --seed`:
```
CUSTODY_LLM_BASE_URL=http://localhost:11434/v1
CUSTODY_LLM_MODEL=llama3.2:3b
CUSTODY_LLM_ALLOWED_HOSTS=localhost
CUSTODY_LLM_TIMEOUT_SECONDS=120
CUSTODY_INTENT_MODE=llm_only
```
Lab pods are wiped when a session ends, so repeat these steps in each new session. `python3 evaluation/run_llm_eval.py --runs 3`
writes `evidence/llm_results.json`, which the report builder picks up.

## Tests and evidence

* `tests/` — 190 `unittest` tests: rules, tools, NLU, LLM client (fake transport), CLI, dialogue alone with fakes, and 61 scripted
  conversations (`tests/scenarios.py`: 5 use cases, 46 further scenarios, 10 negative/edge tests).
* `evidence/` — generated by `evaluation/run_evaluation.py`: per-scenario transcripts, `test_table.md`
  (expected vs actual), `evaluation_results.json` (intent metrics, task success, latency, environment) and the raw unit-test output.

## Known limitations

See the report for the full list. Main ones: the retained classifier contains 248 hand-written English training utterances, but it is not part of the selected `llm_only` decision path. The LLM requires a running model server and has model-dependent latency; no
spelling correction); there is no real authentication (the approver is identified by the name typed); notifications are
simulated; the stage model is a strict forward chain; the selected LLM path must be evaluated with the configured model before claims are made about general conversational quality.

## Phase snapshots

One repository serves both phases. Phase I is the tag `assignment-1`; Phase II will be `assignment-2`. See `docs/RELEASES.md` for the tagging commands and rules.

## Team ownership

See `CONTRIBUTIONS.md`. AI assistance: this code base was drafted with Claude Code (Anthropic); see the disclosure in the
report and `CONTRIBUTIONS.md`.
