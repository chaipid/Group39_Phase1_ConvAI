# Phase snapshots and releases

One repository and one project are maintained across both phases. Each submission is a **tagged, identifiable snapshot**.

| Snapshot | Tag | Package version | Meaning |
|---|---|---|---|
| Phase I submission | `assignment-1` | `1.x` (`src/custody_assistant/__init__.py`) | Core implementation: ordered custody transfers, custodian and seal checks, supervisor approval, dialogue state, tests, evidence, report |
| Phase II submission | `assignment-2` (later) | `2.x` | Phase I plus the assigned extension (QR/barcode intake, audit logs, controlled tool actions, anomaly reporting) |

## Rules
* Phase II is developed in this same repository (for example on a `phase-2` branch) and merged to `main`; the Phase I tag is never moved or deleted.
* Tags are annotated and pushed, so faculty can check out exactly what was submitted:
  ```bash
  git tag -a assignment-1 -m "Assignment 1 Phase I submission"
  git push origin assignment-1
  git show assignment-1            # commit, author, date
  git checkout assignment-1        # the exact Phase I tree
  ```
* Commits are made by the member who owns the module (see `CONTRIBUTIONS.md`); history is never rewritten or back-dated.

## Tying evidence to a snapshot
`python evaluation/run_evaluation.py` records the Python version, hardware, input-file checksums and, inside a git checkout, the commit and tag in
`evidence/evaluation_results.json`. Run it, commit `evidence/`, then tag. (The recorded commit is the one the evidence was generated on, i.e. the
parent of the commit that adds the evidence; the file checksums identify the exact inputs.)

## Before tagging
1. All members' branches merged; `python -m unittest discover -s tests` passes.
2. `python evaluation/run_evaluation.py` and, if a model was used, `python evaluation/run_llm_eval.py --runs 3`.
3. `python report/build_report.py --pdf`; check the PDF name is `Group_39_A1_PhaseI_Report.pdf`.
4. `.env.example` present, no `.env`, no `data/` or `logs/` committed.
