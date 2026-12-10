"""Report and architecture-document content shared by report/build_report.py.

Keeping tables here as data means docs/architecture.md and the PDF report cannot disagree.
Anything in [square brackets] is a placeholder the group must fill in before submission.
"""

PROJECT_TITLE = "Archaeological Field-Sample Chain-of-Custody Coordinator"

# Group members in the order of the ownership table (Member 1..4). Registration numbers are the student IDs taken from
# the members' BITS e-mail addresses; e-mail addresses themselves are deliberately not stored in the repository.
MEMBERS = [
    ("Sumanth Reddy P", "2025AA05795"),
    ("Chaitra P", "2025AB05200"),
    ("Amith P Kashyap", "2025AA05342"),
    ("Amiya Palai", "2025AA05041"),
]

USE_CASES = [
    ("UC1", "Register a new field sample",
     "\"I collected a new sample at site KD-12\" ... then sample ID, collector and seal supplied over later turns",
     "Asks only for what is missing, summarises, asks for yes/no, then creates the sample; \"who has it?\" resolves to the new sample",
     "Sample exists with the named collector in FIELD; custody history has event 1; reply says SUCCESS only after the write"),
    ("UC2", "Hand a sample over (FIELD -> TRANSIT) with details spread over turns",
     "\"Hand it over to Ben Okafor\" (after asking who has AS-2026-0001), then the current custodian and the seal in separate messages",
     "Uses the remembered sample, does not re-ask for it or for the receiver, confirms, records the transfer, reports the notification as SIMULATED",
     "Holder and stage updated, history shows the new event, no repeated questions"),
    ("UC3", "Reject a handover when the named current custodian does not match the record",
     "\"transfer AS-2026-0003 from Anna Rossi to Priya Nair with seal SL-10003\" (Ben Okafor really holds it)",
     "Explains the mismatch, states no change was made, records an incident, suggests checking who holds the sample",
     "Reply is FAILED (CUSTODIAN_MISMATCH); holder unchanged; incident row written; never says \"done\""),
    ("UC4", "Reject a handover on seal mismatch, then recover",
     "\"transfer AS-2026-0003 from Ben Okafor to Priya Nair, seal SL-10099\", then retry with the right seal",
     "First attempt FAILED (SEAL_MISMATCH) without revealing the seal on record; retry succeeds",
     "No state change after the first attempt; SUCCESS only on the corrected attempt"),
    ("UC5", "Controlled hand-in to STORAGE requiring supervisor approval",
     "Transfer into STORAGE, then \"approve request 1 as Ben Okafor\" (not a supervisor), then \"approve request 1 as Meera Rao\"",
     "PENDING_APPROVAL with the explicit note that custody has not changed; non-supervisor refused; supervisor approval completes it",
     "Custody changes only after the supervisor's approval; every step labelled with its true status"),
]

REQUIREMENTS = [
    ("FR1", "Register a sample with ID, site, collector and seal; reject duplicates and invalid formats."),
    ("FR2", "Transfer custody only forward through FIELD -> TRANSIT -> LAB -> STORAGE."),
    ("FR3", "Reject a transfer when the named current custodian does not match the record."),
    ("FR4", "Reject a transfer when the presented seal does not match the record; never reveal the seal on record."),
    ("FR5", "Require supervisor approval to enter STORAGE; only supervisors may decide; re-check rules at approval time."),
    ("FR6", "Answer who holds a sample, its stage/status and its full custody history, and list the samples on record (all, or those one custodian holds)."),
    ("FR7", "Keep multi-turn context: collect missing details one question at a time, never re-ask known details, resolve \"it\"."),
    ("FR8", "Clarify ambiguity (same first name, unclear request) and ask for confirmation before state-changing actions."),
    ("FR9", "Label every backend action SUCCESS / SIMULATED / FAILED / PENDING_APPROVAL and never over-claim."),
    ("FR10", "Refuse to edit or delete custody history; politely decline out-of-scope requests."),
    ("NFR1", "Runs offline on the standard library only; reproducible from a clean checkout."),
    ("NFR2", "Rejected attempts leave state unchanged and are written to an incident log; changes are transactional."),
    ("NFR3", "Structured logs without raw user text, names or secrets; no secrets in the repository."),
]

OBJECTIVES = [
    ("O1", "All 5 use cases and all scripted scenarios pass end to end", "every scripted conversation passes"),
    ("O2", "No reply claims a status that the backend did not return", "0 unbacked status claims"),
    ("O3", "Invalid transfers never change custody state", "0 state changes in all rejection tests (unit tests)"),
    ("O4", "Intent understanding good enough that wrong guesses are rare", ">= 90 % argmax accuracy and >= 95 % accuracy on accepted predictions (held-out set)"),
    ("O5", "Interactive latency", "well under 100 ms per turn without an LLM call"),
]

TECH_DECISIONS = [
    ("Interface", "Command-line REPL (argparse) plus --once / --script modes",
     "Streamlit, Flask/FastAPI web UI",
     "Appendix A assigns a CLI. Scripted replay gives reproducible transcripts for the evidence. Trade-off: no GUI."),
    ("Storage", "SQLite via the standard sqlite3 module, explicit transactions, foreign keys, UNIQUE(sample_id, seq)",
     "JSON files, an ORM, a server database",
     "Custody changes must be atomic and ordered; SQLite gives ACID transactions with zero set-up. Trade-off: single-writer."),
    ("Intent detection", "LLM classification of masked user text with a fixed allowlist; deterministic rules still handle safety-critical refusals and local replies",
     "Naive Bayes, keyword rules only; hosted agent that writes replies",
     "The LLM is the selected conversational intent handler. The retained Naive Bayes implementation is an offline alternative/benchmark, not a vote or fallback in llm_only. Trade-off: model-server dependency and latency."),
    ("Entity extraction", "Regular expressions for IDs; custodian gazetteer from the database with from/to/actor cue words",
     "Statistical NER, LLM extraction",
     "IDs are formal and safety-critical: a wrong seal ID changes a decision, so extraction must be exact and cannot hallucinate. Trade-off: no typo tolerance."),
    ("LLM use", "llm_only intent reading with a configured local model: the model alone labels masked text; the retained classifier is not consulted for the decision; IDs, names and custody decisions stay deterministic; host allowlist, HTTPS, no redirects",
     "Built-in classifier, hybrid, llm_first, or an LLM acting as the whole agent/writing replies",
     "Keeps conversational understanding with the LLM while custody decisions remain exact and auditable. Trade-offs: model-server dependency, latency and model-dependent errors; a failed or unclear model response asks for clarification rather than silently changing intent source."),
    ("Dialogue management", "Frame-and-slot manager with explicit pending questions (confirm, pick custodian, intent check)",
     "Rasa, a learned policy, an LLM-driven flow",
     "Transparent, unit-testable and easy to explain per turn; matches the small, form-like task. Trade-off: hand-written rules."),
    ("Response generation", "Templates rendered from the typed ToolResult only",
     "LLM-generated replies",
     "Guarantees a reply cannot say more than the backend status allows (no false success). Trade-off: less varied wording."),
    ("Tool contract", "ToolResult(status, action, code, message, data) with four statuses and stable reason codes",
     "Raising exceptions / free-form strings",
     "Required by the brief; stable codes let tests and responses avoid depending on wording."),
    ("Observability", "Standard logging with a JSON formatter; ids, intent, confidence, status and reason codes only",
     "print() debugging; logging full transcripts",
     "Auditable without leaking names, seals or credentials."),
    ("Testing", "unittest; scenario data shared with the evidence generator",
     "pytest plus hand-written screenshots",
     "No installs; the report's test table is generated from the same data the tests run, so they cannot drift."),
]

MODULE_INTERFACES = [
    ("cli.py", "main(argv) -> exit code", "argparse flags -> interactive loop, one message, or script replay; exit code 2 on set-up errors"),
    ("dialogue.py", "DialogueSession.handle(text) -> BotReply(text, intent, results)", "one user turn in, one reply out; owns frame, pending question, last sample"),
    ("nlu.py", "NLU.parse(text, custodians) -> Parse", "sanitise, entities (IDs, custodians + cues, pronoun, ordinal), masked text, intent + confidence, yes/no polarity"),
    ("intent_classifier.py", "IntentClassifier.train(examples), predict(text) -> Prediction", "ranked probabilities and vocabulary coverage"),
    ("llm_fallback.py", "LLMFallback.classify(masked, allowed) -> label | None; validate_endpoint()", "None on any failure or off-list answer"),
    ("tools.py", "CustodyTools: register_sample, transfer_custody, decide_request, get_status, get_history, list_pending, custodian_directory", "each returns ToolResult; SQLite errors become FAILED/DB_ERROR"),
    ("rules.py", "check_transfer(sample, from_id, seal, receiver) -> list[Violation]; requires_approval(stage)", "pure functions, no I/O"),
    ("nlg.py", "render_result(ToolResult) -> str and prompt helpers", "wording depends only on status and data"),
    ("db.py", "connect(), init_schema(), seed_demo_data(), is_initialised()", "schema, synthetic seed data"),
    ("config.py / logging_setup.py", "load_settings(), configure_logging()", "environment-driven settings; JSON log lines"),
]

STATUS_TABLE = [
    ("SUCCESS", "The write really happened and was committed", "Custody recorded; sample registered; request decided"),
    ("SIMULATED", "No real side effect; explicitly a simulation", "Receiver notification (no gateway is called)"),
    ("FAILED", "Rejected by a rule, invalid input, or backend error; nothing changed", "Custodian/seal mismatch, wrong stage order, database error, notification service down"),
    ("PENDING_APPROVAL", "Recorded as a request; custody has not changed", "Transfer into STORAGE awaiting a supervisor"),
]

LIMITATIONS = [
    "The intent model is trained on 248 hand-written English utterances and evaluated on 74 more written by the same authors, so the reported accuracy is optimistic and says little about real users' phrasing. 9 of the 74 held-out messages fall below the 0.6 acceptance threshold and trigger a clarification instead (for example \"good evening\", \"bye for now\").",
    "Details given before the question that needs them are only partly kept: a seal ID sent early is kept and acknowledged, but a person's name sent while the assistant is asking for a sample ID is not placed (it would have to ask whether that person is the current custodian or the receiver); the name is asked for again later.",
    "No spelling correction or fuzzy matching: a mistyped name or ID is not understood and the assistant asks again.",
    "Anyone at the terminal can ask who holds a sample or list every sample (names, stages and sites are shown, seals never are), because there is no login or per-user access control; role-based access is a Phase II item. Messages that do not need holder names (for example refusing a duplicate ID) leave them out.",
    "No real authentication: the approving supervisor is identified by the name typed in the message, so anyone can claim to be a supervisor. Role-based approval is a Phase II item.",
    "The seal check compares a typed 5-digit ID. The seal is never shown, but there is no lock-out after repeated wrong guesses; attempts are only logged as incidents.",
    "The stage model is a strict forward chain with one custodian role per stage: no hand-over within a stage, no return transfers, no multi-hop transfers, and no supervisor override.",
    "Notifications are simulated; no real message is sent. This is stated in every reply that mentions it.",
    "The selected llm_only path has been measured against llama3.2:3b using the separate LLM evaluation workload, on the hardware recorded in evidence/llm_results.json; the result is one model/run and should not be generalized beyond that workload. Most free-text messages wait for a model call, so the assistant depends on the model server and has model-dependent latency. If the model fails or answers unclearly, the assistant asks for clarification; it does not silently use the retained classifier. A cold local model can take over a minute to answer its first request, so the request timeout is configurable.",
    "Context is shallow: it lives only within one session and tracks one task draft plus the last sample mentioned (\"it\" resolves only to that sample), and a restart discards any unconfirmed draft.",
    "Single-user CLI session. Transactions use BEGIN IMMEDIATE and a UNIQUE(sample_id, seq) constraint, but concurrent multi-process use was not stress-tested.",
    "Latency was measured on an in-memory database on a laptop (macOS, Python 3.14.7); it excludes any LLM call and is not representative of a loaded shared server.",
    "Verified on Python 3.14.7 (macOS) and 3.12.3 (BITS Prayogshala). The code uses syntax from Python 3.10 (for example `X | None`) but was not run on 3.10 or 3.11.",
    "Conversation quality was assessed with scripted scenarios written by the developers, not with independent users.",
]

PHASE2 = [
    ("QR/barcode intake", "Add a scan-input channel that feeds the same entity slots (sample ID, seal ID); the identifier formats are already centralised in identifiers.py."),
    ("Audit logs", "Phase I already stores an append-only custody chain and an incident log; extend with actor identity, tamper-evident hashing and an export command."),
    ("Controlled tool actions", "Tools already return typed statuses and support PENDING_APPROVAL; add per-role permissions, an approval queue UI and idempotency keys."),
    ("Anomaly reporting", "Incidents are recorded with reason codes; add rate-based detection (repeated seal mismatches, out-of-hours transfers) and a report intent."),
]

REFERENCES = [
    "BITS Pilani WILP, Conversational AI (S1-26_AIMLCZG521): Assignment 1 Phase I brief and course handout (L1-L8).",
    "McCallum, A. and Nigam, K. (1998). A comparison of event models for Naive Bayes text classification. AAAI-98 Workshop on Learning for Text Categorization.",
    "Jurafsky, D. and Martin, J. H. Speech and Language Processing (3rd ed. draft), chapters on chatbots and dialogue systems (frame-based dialogue and slot filling).",
    "Python Software Foundation. Python 3 documentation: sqlite3, unittest, logging, re, urllib.",
    "SQLite documentation: transactions (BEGIN IMMEDIATE), foreign key support, UNIQUE constraints (sqlite.org).",
    "Anthropic. Claude Code (Claude Sonnet 5.5), used as an AI coding assistant for this project; see the AI-assistance disclosure.",
]

# (id, how it was found, defect, status). Only defects actually observed in this project are listed.
DEFECTS = [
    ("DEF-1", "Clean-room unzip test", "The submission zip and .gitignore excluded every folder named data/, which removed src/custody_assistant/data/intent_examples.json; the app failed to start from a fresh copy (28 test errors).", "Fixed: ignore only the root /data/ and /logs/; clean-room test re-run (all tests pass)."),
    ("DEF-2", "Same clean-room test", "A missing training-data file was reported as a database problem, which misled diagnosis.", "Fixed: reported as a configuration error naming the training data; test added."),
    ("DEF-3", "Held-out evaluation", "Out-of-domain text got near-certain confidence (for example \"how do I bake bread\" as help), so the low-confidence path never fired.", "Fixed: confidence scaled by vocabulary coverage. Residual: \"show me the commands\" is still accepted as a history request (see the misclassified-utterance table in Section 7)."),
    ("DEF-4", "Review against the brief", "The help text omitted yes/no, cancel, \"it\" and quit.", "Fixed; test added."),
    ("DEF-5", "Tests run with -W error::ResourceWarning", "An HTTP error response was left open when a redirect was refused; SQLite connections leaked on start-up failure paths.", "Fixed; tests added."),
    ("DEF-6", "First live Ollama request in the lab", "The first request to a cold local model took over a minute, longer than the fixed 8 s timeout, so the model path would silently fail.", "Fixed: timeout is configurable (CUSTODY_LLM_TIMEOUT_SECONDS); warm-up step documented."),
    ("DEF-10", "Code review prompted by a lab transcript; reproduced with scenario S10", "After \"which one first?\" for a message containing two sample IDs, answering with only an ID (no full sentence) gave a generic \"what would you like to do\" and dropped the original question. (The lab transcript itself, where the user answered with a full sentence, behaved correctly.)", "Fixed: the task stays open waiting for the sample ID; scenario S10 fails if the fix is removed."),
    ("DEF-11", "Manual lab test (Prayogshala) with the llama3.2:3b model", "\"give me history of S-2026-0003\" (a mistyped ID) was refused as an edit request: the typo made the built-in classifier unsure, the small model labelled the sentence as an edit request, and in llm_first mode its label overrode the built-in guess. The mistyped ID was also silently ignored.", "Fixed: IDs shaped like sample IDs are flagged (\"I could not read 'S-2026-0003'... did you mean AS-2026-0003?\") and masked so the intent is understood; a model refusal/chit-chat label no longer overrides a plausible built-in task, the assistant asks first; scenario S11 and mode tests added."),
    ("DEF-12", "New leakage unit test", "5 of the 71 held-out utterances were identical to training sentences (for example \"help\", \"hey\", \"exit\"), so the first reported intent accuracy was slightly optimistic.", "Fixed: the 5 items were replaced by fresh paraphrases and the numbers re-measured (evaluation summary in Section 7); the test now also covers the model workload."),
    ("DEF-13", "Manual lab test and regression test after adding training phrasings", "\"give me history of AS-2026-0002\" was refused as an edit request by the 3B model. Adding more \"history of X\" training sentences then made edit/delete requests read as view requests (word counts drowned out the verb).", "Fixed: the model is given a description of every intent; a confident built-in task is not overridden by a refusal label; contrastive training examples; and a narrow rule for clearly destructive commands (\"delete/erase/wipe ... history\")."),
    ("DEF-14", "Manual lab test (Prayogshala), llm_only mode", "A stray, meaningless entry (\"Group39_\") was treated as a request because the model had to pick one of the known intents for it.", "Fixed: the model may answer \"unclear\"; the assistant then asks the user to rephrase and any open question stays open. Tests added."),
    ("DEF-15", "Offline check of one-word inputs", "The words \"history\" and \"custody history\" were refused as edit requests by the built-in classifier (the training data had many edit examples containing \"custody history\" and no short view examples).", "Fixed: short view phrasings and short edit phrasings added to the training data; scenario S12 added; leakage test still passes."),
    ("DEF-16", "Manual lab test (Prayogshala), llm_only mode", "A vague single word (\"custody\") was silently assumed to be a request and the assistant asked for a sample ID, instead of asking what the user wants (the brief asks for clarification questions on ambiguous requests).", "Fixed: in llm_only mode a one- or two-word message with no ID or name is confirmed (\"Do you want to see a sample's custody history?\") unless it is one of the assistant's own one-word commands; tests added."),
    ("DEF-17", "Manual lab test (Prayogshala)", "\"give list of custody u have\" (an overview request) could only be answered by asking for one sample ID: there was no way to list samples.", "Fixed: new list_samples intent and tool (all samples, or those one custodian holds; never shows seals); scenario S13 and tool tests added."),
    ("DEF-18", "Manual lab test (Prayogshala)", "\"Who has XYG\" asked for a sample ID without saying that XYG was not recognised.", "Fixed: unfamiliar code-like words are named (\"I did not recognise 'XYG' as a sample ID\"); scenario S14 and a test added."),
    ("DEF-19", "Manual lab test (Prayogshala)", "Sample IDs typed the way people type them were not understood: \"AS-2026 0001\" (space) was ignored, \"2026-0001\" (prefix left off) got no help, and \"As 2026 001\" was answered with a greeting.", "Fixed: IDs with spaces, underscores, no separator or lower case are accepted for the AS prefix and normalised; partial or short IDs are reported back with a suggestion; scenario S15 and tests added."),
    ("DEF-20", "Test of a new help hint (built-in mode)", "\"Who holds a sample\" was read as a request to register a new sample by the built-in classifier (the words \"a sample\" outweighed \"who holds\"), though the model path handled it correctly.", "Fixed: matching status phrasings added to the training data; test added. Found because the built-in classifier is the backup when no model is reachable."),
    ("DEF-21", "Manual lab test (Prayogshala)", "A bare name typed after an off-topic aside was silently taken as the answer to an earlier, still-open question, so the next question (\"Who is receiving the sample?\") looked unexplained.", "Fixed: every answer is echoed (\"Noted: current custodian Ben Okafor.\"); the open task stays open until finished or cancelled; scenario S16 added."),
    ("DEF-22", "Manual lab test (Prayogshala)", "When registering, the assistant asked \"Which sample ID is this about?\" and offered \"Say 'it' for <the last sample>\", which invites registering a sample that already exists.", "Fixed: registering asks for a NEW sample ID, never offers 'it' or the list hint, and 'it' is not accepted as a new ID; scenario S17 added."),
    ("DEF-23", "Manual lab test (Prayogshala)", "Answering \"Who is the current custodian?\" with an unusable reply (\"d\") produced \"That is outside what I can help with\", as if the user had changed topic.", "Fixed: a short unusable reply to the assistant's own question is explained (\"I could not find a registered custodian in 'd'\") and the same question is repeated; longer off-topic sentences are still redirected; scenario S18 and a model-path test added."),
    ("DEF-24", "Manual lab test (Prayogshala)", "A meaningless fragment (\"A S\") was guessed into a task (\"Do you want to register a new sample?\").", "Fixed: the \"do you mean ...?\" guess needs at least one real word of three or more letters; scenario S19 added."),
    ("DEF-25", "Manual lab test (Prayogshala)", "Registering a sample ID that already exists (AS-2026-0003) was accepted (\"Noted: sample ...\") and only refused at the very end, after all other details had been collected.", "Fixed: the ID is checked as soon as it is given and the user is asked for a different one; the message does not reveal who holds the existing sample (least disclosure, raised in review); scenario S20 added. (The backend still enforces uniqueness as the final authority.)"),
    ("DEF-26", "Manual lab test (Prayogshala)", "\"how to register a sample\" was not answered: once as \"I did not understand\", then taken as a register command that merely repeated the open question.", "Fixed: how-to questions (with typo tolerance) get a worked example for that task and never disturb the open task; mentioned in help; scenario S21 and tests added."),
    ("DEF-27", "Manual lab test (Prayogshala)", "While a register draft was asking for a new sample ID, typing a person's name (\"Anna Rossi\") silently replaced the draft with a transfer task, and the next name was noted as the receiver.", "Fixed: an answer made only of IDs, names or numbers that does not fit the open question is explained (\"'Anna Rossi' is not a sample ID\") and the question repeated; scenario S22 added."),
    ("DEF-28", "Manual lab test (Prayogshala), built-in mode", "A single loose word (\"FIELD\", \"Seal\") was turned into a task (\"What sample ID should the new sample have?\") because the built-in classifier is over-confident on single words; the confirmation for vague messages existed only in llm_only mode.", "Fixed: in every mode a one- or two-word message with no ID or name is confirmed (\"Do you want to register a new sample? (yes/no)\") unless it is one of the assistant's own short commands; tests added."),
    ("DEF-29", "Review of the database-down scenario (N10)", "With the database unavailable even `help` and greetings failed, although they need no data.", "Fixed: help, greetings and how-to still work; every data action reports [FAILED] with \"Nothing was changed\"; scenario N10 extended."),
    ("DEF-30", "Adversarial conversation probe", "At the \"which of these people?\" question the prompt offered 'cancel', but typing it was answered \"not one of the options\"; an invalid answer was re-asked without saying it was invalid.", "Fixed: cancel works there, an invalid answer is named as such; scenario S33 added."),
    ("DEF-31", "Manual lab test (Prayogshala)", "\"what Anna Rossi holds\" was not recognised as a list request, and \"Status of sample held by her\" forgot the person just discussed and asked for a sample ID again.", "Fixed: the last person named is remembered; \"her/him\" in a holder phrase refers to them, the sample is found through the holder (or the holder's samples are listed when there are several); with nobody named yet the assistant asks who is meant; scenarios S23 (multi-turn context) and S24 added."),
    ("DEF-32", "Adversarial conversation probe", "At the confirmation step a correction (\"no, the receiver is Carla Gomez\", \"actually the seal is SL-10001\") cancelled the draft or was ignored, and a vague reply did not show what was being confirmed.", "Fixed: a reply carrying new details amends the summary and asks for confirmation again; a bare \"no\" still cancels; the summary is repeated on a vague reply; scenario S25 added."),
    ("DEF-33", "Adversarial conversation probe", "\"to Ben Okafor and Priya Nair\" silently made Priya the current custodian; sender and receiver being the same person was caught only by the backend after confirmation.", "Fixed: two names for one role trigger a which-one question; same-person is caught before confirmation with the other details kept; scenarios S26 and S27 added."),
    ("DEF-34", "Adversarial conversation probe", "After a refused transfer, \"try again\" or just sending the corrected seal started from nothing and re-asked every detail.", "Fixed: the refused transfer's details are kept and only the detail the rule rejected is re-asked (or taken from the same message); scenarios S28 and S32 added."),
    ("DEF-35", "Adversarial conversation probe", "A detail given out of order was not acknowledged, and a real new question in the middle of a task (\"status of it\") was treated as a failed answer to our question.", "Fixed: out-of-order details are kept and acknowledged without echoing the seal; a plausible new task replaces the open one and says so; scenarios S29 and S30 added."),
    ("DEF-36", "Adversarial conversation probe", "Requests the assistant cannot or must not fulfil (show a seal, skip approval, send a message, act on many samples, export, give personal details) got a vague fallback or a wrong reply.", "Fixed: a small rule module (guards.py) gives a specific, honest answer for each, with false-positive tests so ordinary requests are not caught; scenario S31 and unit tests added."),
    ("DEF-37", "Manual lab test (Prayogshala)", "\"is seal on it?\" was read as a transfer and the assistant started asking who is handing the sample over; a question such as \"is the seal SL-10001 correct\" was guessed to be a transfer too.", "Fixed: asking whether a sample has a seal is answered as a status question that starts with \"Yes\" and says the record, not the physical container, is what is known (the seal ID is never shown); asking to confirm a given seal outside a handover is declined with the reason (otherwise seals could be probed by guessing); scenarios S34 and S31 and unit tests added."),
    ("DEF-38", "Review of the strict llm_only change", "A new rule read \"I do not approve request 1, reject it\" as an approval (the word \"approve\" matched before the negation), which would have approved a request the supervisor meant to reject; questions such as \"was any history removed from AS-2026-0001\" were refused as edit requests.", "Fixed: negated approvals are ignored by the rule, and questions about removed records are exempt from the edit-refusal rule; tests added. The held-out benchmark was re-run (accepted accuracy 98.5%)."),
    ("DEF-39", "Clean-copy test without a model", "Two CLI tests failed on a fresh checkout because the strict llm_only default needs a running model; without one the application also did not even answer \"help\".", "Fixed: the CLI plumbing tests pin the offline classifier so the suite passes anywhere; the start-up banner now warns when no model is configured; the literal word \"help\" is always answered; a test covers the strict no-model behaviour."),
    ("DEF-40", "Manual lab test (Prayogshala), llm_only mode", "After the assistant listed the two samples a person holds and asked which one, \"First\" and \"First sample in the list\" were rejected as \"not a sample ID\"; \"status of the sample Priya Nair holds\" ignored the named holder and used the last sample (\"the sample\" read as \"it\"); two clear words (\"Current status\", \"transfer it\") were second-guessed with a yes/no question; typing the sample ID already in the draft at a name question said no custodian was found.", "Fixed: the offered samples are remembered so \"first\", \"the second one\" or \"last one\" picks by position; a named holder beats \"it\"; a message containing a command word or \"it\" is not treated as vague; the repeated sample ID is explained; scenarios S35 and S36 added."),
    ("DEF-41", "Manual lab test (Prayogshala), llm_only mode", "Right after \"list samples\", \"pick first\" was not understood and \"pick first sample\" was read by the model as a request to register a new sample.", "Fixed: the latest list is remembered and \"pick first\", \"select the 3rd one\" or \"the last one\" selects from it by a local rule (no model call); \"it\" then means that sample; the list is forgotten after any change to the data; scenario S37 added."),
    ("DEF-42", "Manual lab test (Prayogshala)", "A first name followed by a different surname was silently taken as the person with that first name: \"Anna Smith\" and \"Anna Ro\" both became Anna Rossi, so a wrong person could be named as custodian.", "Fixed: after a first-name match the next word must be that person's registered surname (the full surname narrows between people with the same first name); a different or incomplete surname such as \"Anna Smith\" or \"Anna Ros\" matches nobody and the question is repeated; scenario S38 and unit test added."),
    ("DEF-43", "Manual lab test (Prayogshala), llm_only mode", "\"How many Anna Rossi holds\" asked \"Which one do you mean?\" instead of answering; once a sample had been chosen from an offered pair, \"first one?\" and \"Her's first one\" were not understood.", "Fixed: \"how many ...\" without a sample ID is answered with the list (its header gives the count); the offered samples stay selectable after one is chosen; possessive lead-ins (\"her first one\") are accepted; scenario S39 added."),
    ("DEF-44", "Manual lab test (Prayogshala), llm_only mode", "While registering, \"seal SL12345\" (no hyphen) was silently ignored and the seal asked for again; a courier named as collector was accepted at the name question and refused only at the very end with [FAILED], after every other detail had been collected.", "Fixed: loosely typed seals (SL12345, sl 12345) are accepted and normalised to SL-12345; a seal with the wrong number of digits is reported by name instead of dropped; a non-collector is refused at the collector question with the reason (the backend still enforces it as the final authority); scenario S40 and unit tests added."),
    ("DEF-45", "Manual lab test (Prayogshala), llm_only mode", "Registering a second sample with a seal already used by another sample was refused only at the very end, after all other details had been collected (the backend rule SEAL_IN_USE was correct but late).", "Fixed: the seal is checked as soon as it is given and a different one is asked for, keeping the other details; a replacement seal at a handover is checked the same way; the backend remains the final authority; scenario S41 and a tool test added. Trade-off noted: refusing a duplicate necessarily tells the user that the number is in use, as the backend already did."),
    ("DEF-46", "Manual lab test (Prayogshala), llm_only mode", "\"ending number 003\" (choosing a sample from two offered) was labelled a farewell by the model and answered \"Goodbye\", dropping the open question; \"It's seal?\" and \"Seal id of sample ...\" got a status line or a yes/no guess instead of the seal refusal; \"Does ben hold with seal SL-12345\" was answered as a lookup (a seal-guessing oracle); \"transfer what anna has with SL-12345\" returned a status instead of starting a transfer.", "Fixed: a number such as \"003\" or \"0003\" picks the one offered sample ending in it, by a local rule that the model cannot override; seal-field questions get the seal refusal; a question naming a specific seal is declined with the reason; \"transfer what Anna has\" finds the sample through its holder, takes the holder as current custodian and goes on with the transfer; scenario S42 and guard tests added."),
    ("DEF-47", "Manual lab test (Prayogshala), llm_only mode", "\"Reject AS-2026-0003 sample\" was refused as a bulk request because my guard read \"0003 sample\" as \"3 samples\" (the same bug would have refused any command with an ID followed by the word sample); after \"Goodbye. Nothing is left half-done\" the unfinished task was still open and came back on the next message; rejecting with no pending request asked for a request number; \"request number start with?\" was called out of scope.", "Fixed: the bulk guard ignores digits that belong to an ID; a farewell really drops the open task and says so; approve or reject with nothing pending says so at once; ID-format questions (seal, sample, site, custodian, request) are answered with the format; scenario S43 and guard tests added."),
    ("DEF-48", "Manual lab test (Prayogshala), llm_only mode", "After answering \"no\" at a confirmation, the reply said \"Tell me the corrected details if you want to retry\", but a correction such as \"Seal id is SL-12345\" was treated as a new request and answered \"Which sample ID is this about?\"; the declined draft had been discarded.", "Fixed: the declined draft is kept until something else starts or completes; a short message carrying a seal, site or name reopens it with the correction applied and asks for confirmation again; scenario S44 added."),
    ("DEF-49", "Manual lab test (Prayogshala), llm_only mode", "An unexpected \"yes\" ended the conversation turn with \"I am not waiting for a yes/no answer right now.\" and nothing else; a \"yes\" or \"no\" sent while a detail was being asked for was answered \"I did not understand that. Could you rephrase it\" (and with the full help text on the second try); \"2nd in the sample list\" was read as the pronoun \"the sample\" and picked the last sample; a seal sent with no task open was turned into a guessed lookup.", "Fixed: a stray yes/no says what is expected next (the open question, or what can be done with the sample just discussed, or how to reopen a cancelled or refused request); the ordinal is read as a position before the pronoun; a bare seal is explained (no transfer or registration is open) instead of guessed; scenarios S45 and S46 and a model-label test added."),
    ("DEF-50", "Manual lab test (Prayogshala), llm_only mode", "\"list first 2 samples\" and \"list first two samples only\" listed all four samples (the number was ignored) and \"list first two only\" was not understood.", "Fixed: \"first/last/top N\" (digits or words) limits a list and the reply says which part of how many is shown (\"First 2 of 4 sample(s) on record\"); the limit is validated in the tool (1 to 100); a list command with a limit is recognised by a local rule; picking afterwards uses the part shown; scenario S47 and tool tests added."),
    ("DEF-51", "Manual lab test (Prayogshala), llm_only mode", "While registering, \"seal id 12355\" (the word seal and five digits, no SL- prefix) was answered \"I did not recognise '12355' as a sample ID\", although a sample ID was already in the draft and the user was giving the seal.", "Fixed: with the word \"seal\" in front, five bare digits are taken as that seal number (normalised to SL-12355 and shown back at confirmation), a wrong count is reported as an unreadable seal, and bare digits without the word \"seal\" are not taken as a seal; scenario S48 and unit tests added."),
    ("DEF-52", "Manual lab test (Prayogshala), llm_first mode", "\"no help\" was read as a plain \"no\" and answered \"I am not waiting for a yes or no answer\" instead of showing help (the yes/no check looks only at the first word).", "Fixed: when nothing is waiting for a confirmation, a leading yes/no word is ignored if a real request follows (\"no help\", \"ok list samples\"); a bare yes/no still gets the explanatory reply; a no with a correction at a confirmation is unchanged; scenario S49 added."),
    ("DEF-53", "Manual lab test (Prayogshala), llm_only mode", "\"I don't have it\" at the seal question was answered \"outside what I can help with\"; after a [FAILED] stage-order refusal, \"what is the issue\" got no explanation, and the refusal itself gave no hint how to fix it.", "Fixed: a user who does not have the detail being asked for is told why it is needed and what to do (for the seal: read it from the container, tell a supervisor if it is missing or different); \"what is the issue\", \"why\" or \"how do I fix\" after a refusal repeats the reason(s), explains the rule and the fix, and says nothing was changed; the stage-order refusal now carries a tip and names who may receive the sample at the next stage (for example the couriers); scenario S50 added."),
    ("DEF-54", "Evaluation review and lab chat", "(a) The evaluation counted the refusal to \"email Ben\" as an unbacked status claim, because its explanation text contained the literal tag \"[SIMULATED]\" with no tool result behind it; (b) \"who transferred recently to ben\" and \"to whom she recently transferred her samples\" were answered with an unrelated question (\"Which sample ID?\") or an unrelated fact (\"Anna holds no samples\"); (c) \"history of AS-2026-0001\" scored only 0.53 offline against the edit-history phrases; (d) the report builder reported \"wrote ... .pdf\" when Chrome failed and an older PDF was still on disk.", "Fixed: explanatory texts never contain a status tag (a test enforces this for every fixed text, and the evaluation now reports 0 unbacked claims); searching recent handovers across all samples is declined honestly with what the assistant can do instead; view-history phrasings added to the training data; the builder prints to a temporary file and replaces the PDF only on success, so a failed print can no longer pass as fresh. Scenario S51 and tests added."),
    ("DEF-7", "Manual lab test", "Pasting several messages at once is read as one message; with two sample IDs the assistant asks which to handle first.", "Open, by design: one request at a time. Documented in the help text."),
    ("DEF-8", "Design review", "Model-dependent paraphrases can be unclear and require clarification; conversational quality depends on the selected LLM and workload.", "Open limitation: the selected llm_only path is measured separately on the 24-item LLM workload; broader user evaluation remains future work."),
    ("DEF-9", "Design review", "No authentication (approver identified by typed name) and no lock-out after repeated seal mismatches.", "Open: listed in Limitations; planned for Phase II."),
]

# D2: "identify input preprocessing, retrieval/model/intent handling, application logic, state persistence and response generation"
PIPELINE_STAGES = [
    ("Input preprocessing", "nlu.sanitize_input, nlu.extract_entities", "Length and control-character checks; regular-expression extraction of sample, seal, site, request and custodian references (tolerating spaces, case and typos); entities masked before classification."),
    ("Retrieval", "Not applicable in Phase I", "Every query is an exact lookup in SQLite (who holds sample X, its history, the list of samples), so there is no document retrieval. Retrieval-augmented generation over collection records is the Phase II extension."),
    ("Model / intent handling", "nlu.NLU.parse, llm_fallback", "The selected llm_only path uses a local language model (Ollama) for intent; deterministic entities, guardrails, yes/no, how-to and ordinal handling remain local. The Naive Bayes classifier is retained as an explicit alternative/benchmark, not used in llm_only."),
    ("Application logic", "dialogue.DialogueSession, rules.check_transfer, tools.CustodyTools", "Slot filling, clarification, confirmation, task switching; custodian, seal and stage-order rules; supervisor approval; all enforced in the tool layer inside SQLite transactions."),
    ("State persistence", "SQLite (db.py); dialogue state in memory", "Custody state, history, requests and incidents persist in SQLite. The dialogue state (open task, pending question, last sample) lives per session and is deliberately not persisted."),
    ("Response generation", "nlg.py", "Templates rendered from typed ToolResult objects, so a reply can never claim more than the backend status allows. No generated free text."),
]
