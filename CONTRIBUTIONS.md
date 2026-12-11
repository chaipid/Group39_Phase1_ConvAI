# Individual contributions — Group 39

> **DRAFT: the group must edit this file.** (Challenges for Members 1 and 4 happened during development; the Member 2
> and 3 items are design risks that were handled up front. Describe your own real experience in the video.) Names, registration numbers, commit IDs, video timestamps and the
> challenge/resolution text below are placeholders or suggestions. Each member must be able to explain, run and defend
> their own module (the faculty may ask for a live walkthrough). Replace every `[ ]` before submission, and make sure
> the commit history, report and video agree with this table.

## Ownership matrix

| Member | Registration No. | Module owned | Files / functions | Demonstrated in video | Repository evidence |
|---|---|---|---|---|---|
| Member 1 — Sumanth Reddy P | 2025AA05795 | Language understanding | `nlu.py` (`sanitize_input`, `extract_entities`, `NLU.parse`), `intent_classifier.py` (`IntentClassifier`), `llm_fallback.py`, `guards.py` (refusals), `data/intent_examples.json`, `evaluation/intent_eval.json`, `evaluation/llm_eval.json`, `evaluation/run_llm_eval.py`, `evidence/llm_results.json`, `scripts/nlu_inspect.py`, `docs/nlu.md`, `tests/test_nlu.py`, `tests/test_guards.py`, `tests/test_llm_fallback.py`, `tests/test_llm_http.py`, `tests/test_intent_modes.py`, `tests/test_nlu_inspect.py`, `tests/test_llm_eval.py` | [mm:ss – mm:ss] run `scripts/nlu_inspect.py` on 3 inputs (masked text, intent, confidence, source, entities); LLM evaluation results | Module: `07ed447`, `0a785ed`, `70651c6`, `3cc1b88`, `2e1d296`; tests: `f365c03`, `60884d1`, `819f270`; LLM evaluation: `433c6f8`, `a4ace34`, `ac01e88` (3 runs, RTX PRO 4500); fixes and tooling: `04c4f5a`–`fc54c74` (dash normalisation, damaged-seal false positive, `llm_only` abstention, "delete nothing", `nlu_inspect.py`, prompt-injection tests, `--modes all`, `docs/nlu.md`). Bug fixes 2, 4 and 11 in `nlu.py` (see `BUG_FIXES.md`) were pushed in `950a62c` by Chaitra P on behalf of the group |
| Member 2 — Chaitra P | 2025AB05200 | Dialogue, replies and the `src/` folder structure | `__init__.py` (package marker), `models.py` and `identifiers.py` (the shared contract, started first); `nlg.py` (replies built only from tool results) with `tests/test_nlg.py`; `dialogue.py` (`DialogueSession`, slot filling, pending questions, corrections); `tests/test_dialogue_isolated.py` (dialogue tested alone with fakes); presents the folder-level structure of `src/custody_assistant/`; `tests/scenarios.py` (the scripted conversations); `tests/helpers.py` (shared test fixture) | [mm:ss – mm:ss] `src/` structure tour, multi-turn handover (UC2) and ambiguous-name clarification (S7) | [commit IDs] |
| Member 3 — Amith P Kashyap | 2025AA05342 | Database, rules, tools, diagrams and evidence | `db.py`, `rules.py`, `tools.py` (`transfer_custody`, `decide_request`), `scripts/view_db.py`, `evaluation/run_evaluation.py`, `evaluation/metrics.py`, `evaluation/environment.py`, `tests/test_scenarios.py` (runs the scripted conversations), `docs/make_diagrams.py` (architecture diagrams), `tests/test_rules.py`, `tests/test_tools.py` | [mm:ss – mm:ss] seal/custodian mismatch rejection (UC3, UC4), supervisor approval (UC5), evidence folder | [commit IDs] |
| Member 4 — Amiya Palai | 2025AA05041 | Interface, configuration, logging and report | `cli.py` (`main`, `parse_args`, `_open_session`, `_run`, `build_nlu`, `build_session`, `run_interactive`, `run_script`, `model_reachable`, `warn_if_model_unreachable`), `config.py` (`load_env_file`, `load_settings`, `Settings`, `ConfigError`), `logging_setup.py` (`JsonFormatter`, `configure_logging`, `get_logger`), `run.py`, `__main__.py`, `docs/architecture.md`, `docs/RELEASES.md`, `report/build_report.py`, `report/content.py`, `tests/test_cli.py`, `tests/test_config.py` | [mm:ss – mm:ss] start-up and banner, `--once` / `--script` / `--transcript`, settings from `.env`, JSON log lines, model-server warning, `test_cli` + `test_config` run, report build | Module: `47c861c` (`logging_setup.py`), `cb4558d`, `f3f0d0c` (`config.py`), `8cb136b` (`cli.py`), `36d7c6e` (`__main__.py`), `87beaf1` (`run.py`); tests: `6d43e98` (`test_config.py`), `8f63572` (`test_cli.py`); docs: `9e12926` (`architecture.md`), `146103f` (`RELEASES.md`); report: `620d1ab`, `722489d`, `c4ce368` (`content.py`, incl. DEF-55 to DEF-61), `1fa0d6b` (`build_report.py`); diagram files uploaded: `ad2855e` (`docs/make_diagrams.py`), `d0accff` (`docs/diagrams/*.svg`). Bug fix 6 in `cli.py` (model-server check, DEF-59; see `BUG_FIXES.md`) was pushed in `950a62c` by Chaitra P on behalf of the group (`git log --author=2025aa05041`) |

## How the work is divided (why the ownership is unambiguous)

The code is layered, and each member owns one layer that can be run and tested on its own:

1. **Shared contract** — `models.py` and `identifiers.py` (the result type, statuses, stages and ID formats) were agreed
   by all four members first, because other files import them; Chaitra P (Member 2) started and maintains them, and they
   import nothing else from the project. `config.py` and `logging_setup.py` (Member 4) are the other two files with no
   project imports.
2. **Independent layers** — rules and data (Member 3), language understanding (Member 1), the conversation manager
   (Member 2), and the interface, replies, settings and report (Member 4). Each layer talks to the others only through the
   contract, so a member can test their layer without the others.
3. **Integration** — the scripted conversations in `tests/scenarios.py` run all layers together.

The initial import of `src/` into the repository was pushed by Chaitra P on behalf of the group; later commits are made by
each member for their own files. History is not rewritten or back-dated.

## One technical challenge and its resolution per member (suggested — rewrite in your own words)

* **Member 1:** raw Naive Bayes was ~100 % confident on out-of-domain text ("how do I bake bread"), so low-confidence
  gating never fired. Fix: average the log-likelihood over the number of features, then scale the final confidence by
  vocabulary coverage so unseen words count as missing evidence (`IntentClassifier.predict`, `NLU.parse`).
  Second challenge: the damaged-seal detector fired on damage to *other* objects ("seal intact, the box is broken"),
  and a damaged seal locks the sample for good. Fix: ignore the match when another object is named between "seal" and
  the damage word, unless it only says where the seal is ("the seal on the box is broken") (`seal_reported_damaged`, `4af5749`).
* **Member 2:** design risk — slot values could leak between cases (a draft for one sample reusing the previous
  custodian when the user switches to another sample). Resolution: a different sample ID clears the draft's slots (`_fill_slots`); covered by
  `ResilienceTests.test_different_sample_does_not_inherit_old_slots`.
* **Member 3:** design risk — a request approved later could act on stale facts (e.g. the sample was locked in the
  meantime). Resolution: approval re-runs every
  rule inside the same transaction and closes the request instead of applying it (`decide_request`); covered by
  `test_request_invalid_at_approval_time_is_closed_not_applied`.
* **Member 4:** when the selected `llm_only` mode ran with the model server stopped, every reply was "I am not sure what
  you want to do" and nothing said why; the start-up warning only covered a missing model setting (found in the
  cross-version comparison, DEF-59). Fix: at start-up `warn_if_model_unreachable` makes one quick request to the
  configured server (`model_reachable`, 2 s timeout; any HTTP answer counts as reachable) and, if it is down, prints a
  warning to start the model server or use `CUSTODY_INTENT_MODE=builtin`; covered by `Bug6ModelServerDownIsAnnounced`.
  Earlier challenge: SQLite connections leaked on start-up failure paths (found with `-W error::ResourceWarning`). Fix:
  `_open_session` closes the connection on any failure, even Ctrl-C, and re-raises; test fixtures close theirs at exit.

## Contribution declaration

We declare that the identified contributions are accurate, code and evaluation evidence are authentic, AI assistance is
disclosed, and every member can explain and reproduce their own work.

| Member | Registration No. | Owned source files / tasks | Commit IDs / evidence | Signature / date |
|---|---|---|---|---|
| 1 — Sumanth Reddy P | 2025AA05795 | Language understanding: `nlu.py`, `intent_classifier.py`, `llm_fallback.py`, `guards.py`, intent training/evaluation data, LLM evaluation (`run_llm_eval.py`, `llm_results.json`), `scripts/nlu_inspect.py`, `docs/nlu.md` and their tests | All commits by `sumanth`, from `07ed447` to `fc54c74` (`git log --author=sumanth`) | Sumanth Reddy P / 2026-12-11 |
| 2 — Chaitra P | 2025AB05200 | [ ] | [ ] | [ ] |
| 3 — Amith P Kashyap | 2025AA05342 | [ ] | [ ] | [ ] |
| 4 — Amiya Palai | 2025AA05041 | Interface, configuration, logging and report: `cli.py`, `config.py`, `logging_setup.py`, `run.py`, `__main__.py`, `docs/architecture.md`, `docs/RELEASES.md`, `report/build_report.py`, `report/content.py` and their tests (`tests/test_cli.py`, `tests/test_config.py`); cross-version comparison and bug-fix review (DEF-55 to DEF-61) | All commits by `2025aa05041-amiya`, from `47c861c` to `c4ce368` (`git log --author=2025aa05041`); bug fix 6 in `950a62c` | Amiya Palai / [date] |

## AI assistance disclosure

Claude Code (Anthropic, model Claude Sonnet 5.5) was used to draft the application code, tests, evaluation scripts,
diagrams and documentation from the assignment brief (Group 39 topic: chain-of-custody coordinator; Python/CLI/SQLite).
Generated components: every file in this repository except the assignment text itself. The group is responsible for
reviewing, running and being able to explain all of it. [Group: confirm here which parts each member reviewed, and
describe any changes you made after generation.]

Claude (claude.ai, Anthropic) was also used by Amiya Palai (Member 4) to compare this version with an alternative
implementation on 26 common test conversations, to find the defects recorded as DEF-55 to DEF-61, to draft their fixes and
`tests/test_bug_fixes.py`, and to update `report/content.py`. Each fix was reviewed and run by the owner of the file it
changed before it was committed.
