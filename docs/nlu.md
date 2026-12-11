# Language understanding (NLU) — design notes

Owner: Member 1 (Sumanth Reddy P). Files: `src/custody_assistant/nlu.py`, `intent_classifier.py`, `llm_fallback.py`,
`guards.py`, `data/intent_examples.json`. Inspect any message with `python scripts/nlu_inspect.py "<message>"`.

## 1. What this layer does

It turns one user message into a `Parse`: **what the user wants** (intent + confidence + who decided it) and **what
they named** (sample, seal, site, request, people). It never changes data and never writes a reply; the dialogue
manager (`dialogue.py`) decides what to do with the `Parse`.

```
message ─► sanitise ─► extract entities (rules) ─► mask ─► decide intent (rule │ classifier │ model) ─► Parse
                              │                                                     ▲
                              └──────────── entities are never taken from the model ┘
```

## 2. Interface

| Call | Returns | Notes |
|---|---|---|
| `NLU.from_examples(llm=None, mode=...)` | `NLU` | trains the classifier from `data/intent_examples.json` at start-up (milliseconds) |
| `NLU.parse(text, custodians)` | `Parse` | raises `InvalidInput` for empty / over-long / non-text input |
| `sanitize_input(text)` | `str` | first line of defence (see 3.1) |
| `extract_entities(text, custodians)` | `(Entities, masked_text)` | pure rules, no model |
| `seal_reported_damaged(text)` | `bool` | "the seal is broken" → `True` (see 3.3) |
| `LLMFallback.classify(masked, labels)` | label or `None` | `None` on any failure or off-list answer |

Main `Parse` fields: `intent`, `confidence`, `source` (`rule`, `nb`, `llm`, `llm+nb`), `masked`, `entities`,
`polarity` (yes/no), `entity_only`, `unsupported` (refusal key), `how_to`, `llm_attempted`.

## 3. Pipeline in detail

### 3.1 Sanitise
* Rejects non-text, empty, and messages over 500 characters (`MAX_INPUT_CHARS`).
* Unicode NFKC folds look-alike characters; typographic dashes (‐ ‑ ‒ – — −) become `-`, so an ID pasted from a
  PDF or Word document (`AS‑2026‑0001` with non-breaking hyphens) is still recognised.
* Control characters and newlines become spaces; runs of spaces collapse.

### 3.2 Entities (regular expressions + custodian gazetteer)
Extracted in a fixed order, each replaced by a placeholder so later patterns cannot re-read its digits:

| Entity | Example input | Normalised | Placeholder |
|---|---|---|---|
| Sample ID | `AS-2026-0001`, `as 2026 0001` | `AS-2026-0001` | `SAMPLEID` |
| Seal ID | `SL-10001`, `sl 10001`, `seal id 10001` | `SL-10001` | `SEALID` |
| Replacement seal | `new seal SL-20001`, `resealed with …` | `new_seal_ids` | `SEALID` |
| Site code | `KD-07` | `KD-07` | `SITEID` |
| Request number | `request 1`, `#1`, `approve 1` | `1` | `REQNO` |
| Custodian | `Anna Rossi`, `Anna`, `Rossi`, `C-001`, `Dr Rossi` | `C-001` (+ role cue) | `PERSON` |

* **Near misses are reported, never dropped**: `SL-123`, `SL-1X001`, `S-2026-0003`, `2026-0001` are kept as
  "could not read …" so the user is told.
* **Role cues** next to a name decide its slot: `to X` → receiver, `from X` / `X is handing over` → giver,
  `by X` / `as X` → actor (approver, collector). `to Ben and Priya` gives both names the receiver cue.
* **Names must match the register**: a first name shared by two people (`Priya`) is ambiguous and the dialogue asks
  which one; a first name followed by a different or incomplete surname (`Anna Smith`, `Anna Ros`) matches nobody.
* References: `it` / `this sample` (last sample), `her` / `his samples` (last person), ordinals (`the second one`),
  list limits (`first 3`).

### 3.3 Damaged seal
`seal_reported_damaged` looks for *seal … broken/torn/cut/damaged/tampered/opened/missing/ripped/split/loose* (or
*broken seal*). A damaged seal makes the backend refuse the transfer **and lock the sample**, so false alarms are
costly and the detector ignores:
* negation: "the seal is **not** broken", "seal hasn't been opened";
* damage to another object named in between: "seal intact, the **box** is broken", "seal fine but the **label** is torn".

An object after a preposition still counts as the seal's location ("the seal **on the box** is broken" → damaged).

### 3.4 Masking
Names become `PERSON` and IDs become placeholders. The classifier and the model only ever see the masked text
(e.g. `transfer SAMPLEID from PERSON to PERSON seal SEALID`), so they judge the *shape* of the request and no
identifier or name leaves the machine.

### 3.5 Intent: rules first
Checked in order; the first match decides with confidence 0.95 and the model is not asked:

1. **Edit/delete records** (`delete the history…`, `remove the entry…`) → `modify_history` (always refused).
   Questions about deletion ("was anything deleted?") and "delete nothing, just show…" are exempt.
2. Approve / reject wording with a request number (not in `llm_only`).
3. History phrasings a small model confuses with edits ("paper trail") (not in `llm_only`).
4. `drop this` → cancel; "transfer what Anna has" → transfer; "list first 3 samples" / "how many…" → list;
   "is there a seal on it?" → status.

`guards.py` separately flags requests that are refused or explained honestly (reveal a seal, bypass a check, send a
real e-mail, bulk transfers, unsupported questions).

### 3.6 Intent: classifier and model (by mode)

| Mode | Who decides | When the model is asked |
|---|---|---|
| `builtin` | Naive Bayes only | never |
| `hybrid` | NB; model only when NB is unsure | NB confidence < 0.6 |
| `llm_first` | model, cross-checked by NB | every free-text message |
| **`llm_only`** (selected) | model alone; NB casts no vote | every free-text message |

Short yes/no replies and ordinals ("yes", "the second one") are never sent to the model.

**Naive Bayes** (`intent_classifier.py`, written from scratch): word + word-pair features, Laplace smoothing
(α = 0.5), log-likelihood averaged per feature and scaled (sharpness 6) before softmax; the confidence is then
multiplied by **vocabulary coverage** so off-topic text ("how do I bake bread", 0.597) stays below the 0.6 action
threshold instead of being acted on as a confident intent. Trained on 252 examples over 14 intents; measured on 74 held-out utterances (`evaluation/intent_eval.json`).

**Model client** (`llm_fallback.py`): OpenAI-compatible `/chat/completions` (Ollama locally), temperature 0,
`max_tokens` 12. The system prompt lists each allowed label with a one-line meaning; the reply must be exactly one
label. Safety:

| Risk | Control |
|---|---|
| Data leaves the machine | only masked text is sent |
| Model invents an action | answer must be one allowlisted label, else discarded (`None`) |
| Prompt injection in the message | message is only the user turn; instructions are fixed; approve/reject from the model is always confirmed by the user |
| Wrong or hostile endpoint | host allowlist (`CUSTODY_LLM_ALLOWED_HOSTS`), HTTPS unless loopback, no redirects, 64 KB response cap |
| Model down / slow | any error → `None`; `llm_only` then asks the user to rephrase (no silent fallback to NB) |
| Gibberish | the model may answer `unclear`; the turn is then clarified |

### 3.7 Confidence → what the dialogue does

| Confidence | Dialogue behaviour |
|---|---|
| ≥ 0.6 | act (state changes are still confirmed with yes/no) |
| 0.35 – 0.6 | ask "do you mean …?" |
| < 0.35 | ask the user to rephrase |

Model labels in `llm_only` get 0.7; approve/reject from the model get 0.5 (always confirmed); `unclear` or a failed
call gives 0.2. One or two vague words with no ID or name are capped at 0.5.

## 4. Evaluation

| What | Command | Output |
|---|---|---|
| Classifier on held-out set | `python evaluation/run_evaluation.py` | `evidence/evaluation_results.json` (accuracy, macro-F1, accept/abstain) |
| Model modes on paraphrases | `python evaluation/run_llm_eval.py --runs 3` | `evidence/llm_results.json` |
| All four modes side by side | `python evaluation/run_llm_eval.py --modes all --runs 3` | same file, one column per mode, plus every missed utterance |

*Accepted accuracy* counts only predictions confident enough to act on; *abstained* means the dialogue would ask
instead of acting. For this application a wrong action is worse than a question, so abstaining is preferred to guessing.

## 5. Tests

`tests/test_nlu.py` (sanitising, entities, names, seals, damaged seal, rules), `test_intent_modes.py` (the four
modes with a fake model), `test_llm_fallback.py` (allowlist, label filtering, prompt injection, leakage),
`test_llm_http.py` (real HTTP round trip to a local test server), `test_guards.py`, `test_llm_eval.py`,
`test_nlu_inspect.py`. Run all with `python -m unittest discover -s tests`.

## 6. Known limitations

* English only; no spelling correction beyond near-miss IDs and how-to keywords.
* Name lookup is exact against the register (by design: a custody record must name the registered person).
* Damaged-seal detection is keyword-based; unusual wording ("the tag has a nick in it") is not recognised.
* The model's label quality depends on the model; `llm_only` needs a running model server.
