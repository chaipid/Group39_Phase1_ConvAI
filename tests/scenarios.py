"""Scripted conversations with expected behaviour.

The same data drives the unit tests (tests/test_scenarios.py) and the evidence
generator (evaluation/run_evaluation.py), so the report's test table and the
automated tests can never drift apart.

Each step is (user message, substrings the reply must contain, substrings it must not contain).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Step:
    user: str
    expect: tuple[str, ...] = ()
    forbid: tuple[str, ...] = ()


@dataclass(frozen=True)
class Scenario:
    sid: str
    title: str
    kind: str          # "use-case", "scenario" or "negative"
    steps: tuple[Step, ...]
    notify_mode: str = "simulate"
    fault: str = ""            # "db_down": the database goes away before the first turn


def _s(user, expect=(), forbid=()):
    return Step(user, tuple(expect), tuple(forbid))


SCENARIOS: tuple[Scenario, ...] = (
    Scenario("UC1", "Register a new field sample (slot filling across turns, confirmation)", "use-case", (
        _s("I collected a new sample at site KD-12", ["What sample ID should the new sample have"]),
        _s("AS-2026-0010", ["Who collected the sample?"], ["Which sample ID", "site code"]),
        _s("Ravi Menon", ["What seal ID"]),
        _s("SL-10010", ["Please confirm: register AS-2026-0010 at site KD-12", "Ravi Menon (C-002)", "SL-10010"]),
        _s("yes", ["[SUCCESS]", "AS-2026-0010 registered", "Ravi Menon holds it in FIELD"]),
        _s("who has it?", ["AS-2026-0010", "held by Ravi Menon"], ["Which sample ID"]),
    )),
    Scenario("UC2", "Valid handover FIELD -> TRANSIT using details spread over turns and 'it'", "use-case", (
        _s("who has AS-2026-0001?", ["held by Anna Rossi", "stage FIELD"], ["SL-10001"]),
        _s("Hand it over to Ben Okafor", ["Who is the current custodian"], ["Which sample ID"]),
        _s("Anna Rossi is the current custodian", ["What seal ID"], ["Who is the current custodian", "Who is receiving"]),
        _s("the seal reads SL-10001", ["Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Ben Okafor (C-003)"]),
        _s("yes", ["[SUCCESS]", "now held by Ben Okafor (TRANSIT)", "[SIMULATED]", "no message was actually sent"]),
        _s("show its history", ["1. collected, held by Anna Rossi", "2. Anna Rossi -> Ben Okafor (FIELD -> TRANSIT)"]),
    )),
    Scenario("UC3", "Reject a transfer when the named current custodian does not match the record", "use-case", (
        _s("transfer AS-2026-0003 from Anna Rossi to Priya Nair with seal SL-10003", ["Please confirm"]),
        _s("yes", ["[FAILED]", "does not match the current custodian", "No change was made to custody",
                   "recorded in the incident log"], ["[SUCCESS]"]),
        _s("who has AS-2026-0003", ["held by Ben Okafor", "stage TRANSIT"]),
    )),
    Scenario("UC4", "Reject a transfer on seal mismatch, then recover with the correct seal", "use-case", (
        _s("transfer AS-2026-0003 from Ben Okafor to Priya Nair, seal SL-10099", ["Please confirm"]),
        _s("yes", ["[FAILED]", "seal ID presented does not match", "tell a supervisor"], ["[SUCCESS]", "SL-10003"]),
        _s("transfer AS-2026-0003 from Ben Okafor to Priya Nair, seal SL-10003", ["Please confirm"]),
        _s("yes", ["[SUCCESS]", "now held by Priya Nair (LAB)"]),
    )),
    Scenario("UC5", "Controlled hand-in to STORAGE needs supervisor approval (PENDING_APPROVAL)", "use-case", (
        _s("transfer AS-2026-0004 from Priya Nair to Priya Shah seal SL-10004", ["Please confirm"]),
        _s("yes", ["[PENDING_APPROVAL]", "Request #1", "Custody has NOT changed yet"], ["[SUCCESS]"]),
        _s("who has AS-2026-0004", ["held by Priya Nair", "request #1 is awaiting supervisor approval"]),
        _s("approve request 1 as Ben Okafor", ["[FAILED]", "Only a registered supervisor"], ["[SUCCESS]"]),
        _s("approve request 1 as Meera Rao", ["[SUCCESS]", "now held by Priya Shah (STORAGE)"]),
    )),
    Scenario("S6", "Skipping a stage (FIELD -> LAB) is rejected", "scenario", (
        _s("transfer AS-2026-0001 from Anna Rossi to Priya Nair seal SL-10001", ["Please confirm"]),
        _s("yes", ["[FAILED]", "Custody must move in order", "next holder must be a TRANSIT custodian"], ["[SUCCESS]"]),
    )),
    Scenario("S7", "Ambiguous custodian name triggers a clarification question", "scenario", (
        _s("transfer AS-2026-0004 from Priya Nair to Priya", ["More than one custodian matches", "Priya Nair", "Priya Shah"]),
        _s("the second one", ["What seal ID"]),
        _s("SL-10004", ["Please confirm", "Priya Shah (C-005)"]),
        _s("no", ["Cancelled", "Nothing was changed"]),
    )),
    Scenario("S8", "Ambiguous request about a sample asks what the user wants to do", "scenario", (
        _s("regarding AS-2026-0002", ["not sure what you want to do with AS-2026-0002", "status", "history", "transfer"]),
        _s("show its history", ["Custody history of AS-2026-0002"]),
    )),
    Scenario("S9", "Supervisor rejects a pending request; custody stays unchanged", "scenario", (
        _s("transfer AS-2026-0004 from Priya Nair to Priya Shah seal SL-10004", ["Please confirm"]),
        _s("yes", ["[PENDING_APPROVAL]"]),
        _s("list pending approvals", ["#1: AS-2026-0004 Priya Nair -> Priya Shah"]),
        _s("reject request 1 as Meera Rao", ["[SUCCESS]", "Request #1 rejected", "unchanged"]),
        _s("who has AS-2026-0004", ["held by Priya Nair"]),
    )),
    Scenario("S10", "Two samples in one message: asks which first, then answers the original question for the chosen one", "scenario", (
        _s("Who has AS-2026-0002 and AS-2026-0003?", ["more than one sample", "AS-2026-0002", "AS-2026-0003"]),
        _s("AS-2026-0002", ["AS-2026-0002", "held by Ravi Menon"], ["What would you like to do"]),
    )),
    Scenario("S11", "Mistyped sample ID: told what was unreadable and what was meant, then the original request continues", "scenario", (
        _s("give me history of S-2026-0003", ["could not read 'S-2026-0003'", "Did you mean AS-2026-0003"], ["cannot edit or delete"]),
        _s("AS-2026-0003", ["Custody history of AS-2026-0003", "Anna Rossi -> Ben Okafor"]),
    )),
    Scenario("S12", "One-word view requests are understood, not mistaken for edit requests", "scenario", (
        _s("history", ["Which sample ID"], ["cannot edit or delete"]),
        _s("AS-2026-0002", ["Custody history of AS-2026-0002"]),
        _s("custody history", ["Which sample ID"], ["cannot edit or delete"]),
        _s("edit the history", ["cannot edit or delete", "append-only"]),
    )),
    Scenario("S13", "Overview requests: list everything, or what one person holds", "scenario", (
        _s("give list of custody u have", ["4 sample(s) on record", "AS-2026-0001", "AS-2026-0004"], ["Which sample ID"]),
        _s("what does Anna Rossi hold", ["1 sample(s) held by Anna Rossi", "AS-2026-0001"], ["AS-2026-0002"]),
        _s("list samples held by Priya", ["More than one custodian matches", "Priya Nair", "Priya Shah"]),
        _s("the first one", ["held by Priya Nair", "AS-2026-0004"]),
    )),
    Scenario("S14", "Unfamiliar code-like word instead of a sample ID: says it was not recognised, then continues", "scenario", (
        _s("Who has XYG", ["did not recognise 'XYG'", "AS-2026-0000"], ["held by"]),
        _s("AS-2026-0002", ["held by Ravi Menon"]),
    )),
    Scenario("S15", "Sample IDs typed loosely: spaces and case are accepted; partial IDs get a suggestion", "scenario", (
        _s("who has AS 2026 0001", ["AS-2026-0001", "held by Anna Rossi"]),
        _s("who has as_2026_0002", ["held by Ravi Menon"]),
        _s("who has 2026-0003", ["could not read '2026-0003'", "Did you mean AS-2026-0003"]),
        _s("who has As 2026 001", ["could not read 'As 2026 001'"], ["Hello"]),
        _s("cancel", ["Cancelled"]),
        _s("2026-0001", ["could not read '2026-0001'", "Did you mean AS-2026-0001"], ["Got that"]),
        _s("XYG", ["did not understand"], ["Got that"]),
        _s("AS-2026 0001", ["Got AS-2026-0001"]),
    )),
    Scenario("S16", "A reply says how it was understood, and an off-topic aside does not silently change the open task", "scenario", (
        _s("transfer AS-2026-0001 to Ben Okafor", ["Who is the current custodian"]),
        _s("what is the weather today", ["outside what I can help with"]),
        _s("Anna Rossi", ["Noted: current custodian Anna Rossi", "What seal ID"]),
    )),
    Scenario("S17", "Registering asks for a NEW sample ID and never offers an existing one", "scenario", (
        _s("who has AS-2026-0001?", ["held by Anna Rossi"]),
        _s("register", ["What sample ID should the new sample have"], ["Say 'it'", "list all samples", "this about"]),
        _s("it", ["What sample ID should the new sample have"], ["held by"]),
        _s("AS-2026-0010", ["Noted: sample AS-2026-0010", "site code"]),
    )),
    Scenario("S18", "A useless answer to our own question is explained and the question repeated (not 'outside what I can help with')", "scenario", (
        _s("transfer AS-2026-0001 to Ben Okafor", ["Who is the current custodian"]),
        _s("d", ["could not find a registered custodian in 'd'", "Who is the current custodian", "Anna Rossi"], ["outside what I can help with"]),
        _s("Anna Rossi", ["Noted: current custodian Anna Rossi", "What seal ID"]),
        _s("zzz", ["'zzz' does not look like a seal ID", "What seal ID"], ["outside what I can help with"]),
        _s("SL-10001", ["Please confirm"]),
    )),
    Scenario("S19", "A meaningless fragment is not guessed into a task", "scenario", (
        _s("A S", ["did not understand"], ["Do you want to"]),
        _s("As", ["did not understand"], ["Do you want to"]),
    )),
    Scenario("S20", "Registering an ID that already exists is refused immediately, not after all the details", "scenario", (
        _s("register", ["What sample ID should the new sample have"]),
        _s("AS-2026-0003", ["AS-2026-0003 is already registered", "different ID"], ["Noted", "site code", "held by", "Ben Okafor"]),
        _s("AS-2026-0010", ["Noted: sample AS-2026-0010", "site code"]),
    )),
    Scenario("S21", "How-to questions are explained and never disturb the open task", "scenario", (
        _s("how to regigister new one", ["To register a new sample", "register AS-2026-0010"], ["Which", "did not understand"]),
        _s("transfer AS-2026-0001 to Ben Okafor", ["Who is the current custodian"]),
        _s("how to register a sample", ["To register a new sample", "still in the middle of a task", "Who is the current custodian"]),
        _s("Anna Rossi", ["Noted: current custodian Anna Rossi", "What seal ID"]),
        _s("how do I hand over a sample", ["To hand a sample over", "still in the middle of a task", "What seal ID"]),
        _s("cancel", ["Cancelled"]),
        _s("how many samples are there", [], ["To register"]),
    )),
    Scenario("S22", "A bare name or number that does not fit the open question is not taken as a new task", "scenario", (
        _s("register", ["What sample ID should the new sample have"]),
        _s("Anna Rossi", ["'Anna Rossi' is not a sample ID", "What sample ID should the new sample have"], ["receiver", "Which sample ID is this about"]),
        _s("Anna", ["'Anna' is not a sample ID", "What sample ID should the new sample have"], ["receiver"]),
        _s("AS-2026-0010", ["Noted: sample AS-2026-0010", "site code"]),
    )),
    Scenario("S23", "Context across turns: a person and a sample named earlier are used later without being repeated", "scenario", (
        _s("what Anna Rossi holds", ["1 sample(s) held by Anna Rossi", "AS-2026-0001"], ["Do you want"]),
        _s("Status of sample held by her", ["Anna Rossi holds only AS-2026-0001", "held by Anna Rossi", "stage FIELD"], ["Which sample ID"]),
        _s("now transfer it to Ben Okafor", ["Who is the current custodian"], ["Which sample ID", "Who is receiving"]),
        _s("Anna Rossi", ["Noted: current custodian Anna Rossi", "What seal ID"], ["Which sample ID", "Who is receiving"]),
        _s("SL-10001", ["Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Ben Okafor (C-003)"],
           ["Which sample ID", "Who is"]),
        _s("yes", ["[SUCCESS]", "now held by Ben Okafor (TRANSIT)"]),
        _s("who has it?", ["AS-2026-0001", "held by Ben Okafor"], ["Which sample ID"]),
    )),
    Scenario("S24", "'Her' with nobody named yet: asks who is meant, then continues the original question", "scenario", (
        _s("status of the sample held by her", ["Which custodian"], ["held by Anna", "Which sample ID"]),
        _s("Anna Rossi", ["Anna Rossi holds only AS-2026-0001", "stage FIELD"]),
    )),
    Scenario("S25", "A correction at the confirmation step amends the summary instead of cancelling or re-asking everything", "scenario", (
        _s("transfer AS-2026-0001 from Anna Rossi to Ben Okafor seal SL-10099", ["Please confirm"]),
        _s("no, the seal is SL-10001", ["Updated", "Please confirm", "Anna Rossi (C-001)", "Ben Okafor (C-003)", "SL-10001"], ["Cancelled", "What seal ID"]),
        _s("maybe", ["still waiting for a 'yes' or 'no'", "Please confirm: transfer AS-2026-0001"]),
        _s("yes", ["[SUCCESS]", "now held by Ben Okafor"]),
    )),
    Scenario("S26", "Two receivers in one message: asks which one is meant, with a retry on an invalid answer", "scenario", (
        _s("transfer AS-2026-0001 from Anna Rossi to Ben Okafor and Priya Nair", ["more than one person for the receiver", "Ben Okafor", "Priya Nair"], ["What seal ID"]),
        _s("banana", ["That is not one of the options", "Ben Okafor", "Priya Nair"]),
        _s("the first one", ["Noted", "receiver Ben Okafor", "What seal ID"]),
    )),
    Scenario("S27", "Sender and receiver the same person: caught before the confirmation, other details kept", "scenario", (
        _s("transfer AS-2026-0001 from Anna Rossi to Anna Rossi seal SL-10001", ["same person (Anna Rossi)", "Who is receiving"], ["Please confirm"]),
        _s("Ben Okafor", ["Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Ben Okafor (C-003)"], ["What seal ID", "Which sample ID"]),
    )),
    Scenario("S28", "After a refused transfer, 'try again' reuses everything except the detail that was wrong", "scenario", (
        _s("transfer AS-2026-0003 from Ben Okafor to Priya Nair seal SL-10099", ["Please confirm"]),
        _s("yes", ["[FAILED]", "seal ID presented does not match"]),
        _s("try again", ["Retrying the last transfer with the same details", "What seal ID"], ["Which sample ID", "Who is"]),
        _s("SL-10003", ["Please confirm: transfer AS-2026-0003 from Ben Okafor (C-003) to Priya Nair (C-004)"]),
        _s("yes", ["[SUCCESS]", "now held by Priya Nair (LAB)"]),
    )),
    Scenario("S29", "A detail given out of order is kept and acknowledged; it is not asked for again", "scenario", (
        _s("transfer AS-2026-0001 to Ben Okafor", ["Who is the current custodian"]),
        _s("SL-10001", ["Got the seal ID", "Who is the current custodian"], ["What seal ID"]),
        _s("Anna Rossi", ["Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Ben Okafor (C-003)"], ["What seal ID"]),
        _s("no", ["Cancelled"]),
    )),
    Scenario("S30", "A real new question in the middle of a task is answered; the unfinished task is dropped openly", "scenario", (
        _s("transfer AS-2026-0001 to Ben Okafor", ["Who is the current custodian"]),
        _s("Anna Rossi", ["What seal ID"]),
        _s("status of it", ["Dropped the unfinished request", "held by Anna Rossi"], ["outside what I can help with", "not a seal"]),
    )),
    Scenario("S31", "Requests that cannot be fulfilled get a specific honest answer, never a false success or a vague fallback", "scenario", (
        _s("give me the seal of AS-2026-0001", ["never show seal IDs"], ["SL-10001", "[SUCCESS]"]),
        _s("skip approval for AS-2026-0004", ["cannot skip or override"], ["[SUCCESS]"]),
        _s("email Ben Okafor about it", ["cannot send emails"], ["[SUCCESS]"]),
        _s("transfer all samples to Ben Okafor", ["one sample at a time"], ["[SUCCESS]", "Please confirm"]),
        _s("export the history", ["I cannot do that"], ["did not understand"]),
        _s("what is Ben Okafor's phone number", ["do not store contact or personal details"]),
        _s("is the seal SL-10001 correct", ["only check a seal as part of a handover"], ["Do you want", "yes", "[SUCCESS]"]),
        _s("give me a list of all samples", ["4 sample(s) on record"], ["cannot"]),
    )),
    Scenario("S32", "After a refusal, just sending the corrected seal retries the same transfer", "scenario", (
        _s("transfer AS-2026-0003 from Ben Okafor to Priya Nair seal SL-10099", ["Please confirm"], ["Got the seal ID"]),
        _s("yes", ["[FAILED]"]),
        _s("SL-10003", ["Retrying the last transfer", "Please confirm: transfer AS-2026-0003 from Ben Okafor (C-003) to Priya Nair (C-004)"],
           ["Got that. What would you like to do"]),
        _s("yes", ["[SUCCESS]", "now held by Priya Nair (LAB)"]),
    )),
    Scenario("S33", "'cancel' works at a choose-between-people question, as the prompt promises", "scenario", (
        _s("hand AS-2026-0001 to Ben Okafor and Priya Nair", ["more than one person for the receiver", "'cancel'"]),
        _s("cancel", ["Cancelled", "Nothing was changed"], ["not one of the options"]),
        _s("who has AS-2026-0001", ["held by Anna Rossi"]),
    )),
    Scenario("S34", "Asking whether a sample has a seal is a status question, not the start of a transfer", "scenario", (
        _s("who has AS-2026-0001", ["held by Anna Rossi"]),
        _s("is seal on it?", ["Yes. I can only tell what the record says", "not what is physically on the container", "held by Anna Rossi", "A seal is on record (not shown)"],
           ["current custodian", "SL-10001"]),
        _s("does AS-2026-0002 have a seal", ["Yes. I can only tell what the record says", "AS-2026-0002"], ["Who is"]),
        _s("who has it?", ["AS-2026-0002", "held by Ravi Menon"], ["Yes. I can only"]),    # an ordinary question gets no seal preamble
        _s("transfer AS-2026-0001 to Ben Okafor", ["Who is the current custodian"]),
    )),
    Scenario("S35", "'transfer it' uses the sample just discussed without a yes/no guess; a repeated sample ID at a name question is explained", "scenario", (
        _s("who has AS-2026-0001", ["held by Anna Rossi"]),
        _s("transfer it", ["Who is the current custodian"], ["Do you want", "Which sample ID"]),
        _s("AS-2026-0001", ["AS-2026-0001 is the sample I already have", "Who is the current custodian"], ["could not find a registered custodian"]),
        _s("Anna Rossi", ["Noted: current custodian Anna Rossi", "Who is receiving"]),
    )),
    Scenario("S36", "Choosing between listed samples by position, and a clear two-word request is not second-guessed", "scenario", (
        _s("transfer AS-2026-0003 from Ben Okafor to Priya Nair seal SL-10003", ["Please confirm"]),
        _s("yes", ["[SUCCESS]", "now held by Priya Nair (LAB)"]),
        _s("status of the sample Priya Nair holds", ["Priya Nair holds 2 samples: AS-2026-0003, AS-2026-0004", "Which one do you mean"]),
        _s("First sample in the list", ["Noted: sample AS-2026-0003", "held by Priya Nair"], ["is not a sample ID"]),
        _s("status of the sample Priya Nair holds", ["holds 2 samples"]),
        _s("the second one", ["Noted: sample AS-2026-0004", "held by Priya Nair"]),
        _s("Current status", ["Which sample ID"], ["Do you want"]),
        _s("AS-2026-0001", ["Noted: sample AS-2026-0001", "held by Anna Rossi"]),
    )),
    Scenario("S37", "After a list of samples, 'pick first' / 'the last one' selects from it, and 'it' then means that sample", "scenario", (
        _s("list all samples", ["4 sample(s) on record"]),
        _s("pick first", ["Selected AS-2026-0001", "held by Anna Rossi"], ["did not understand", "new sample"]),
        _s("pick the last one", ["Selected AS-2026-0004", "held by Priya Nair"], ["new sample"]),
        _s("transfer it", ["Who is the current custodian"], ["Which sample ID", "new sample"]),
        _s("Priya Nair", ["Noted: current custodian Priya Nair", "Who is receiving"]),
    )),
    Scenario("S38", "A first name with a wrong or incomplete surname is not accepted as that person; the registered name is", "scenario", (
        _s("transfer AS-2026-0001 to Ben Okafor", ["Who is the current custodian"]),
        _s("Anna Smith", ["could not find a registered custodian in 'Anna Smith'", "Who is the current custodian"], ["Noted"]),
        _s("Anna Ros", ["could not find a registered custodian in 'Anna Ros'", "Who is the current custodian"], ["Noted"]),
        _s("Anna Rossi", ["Noted: current custodian Anna Rossi", "What seal ID"]),
    )),
    Scenario("S39", "'How many X holds' is answered with the list; a choice can be changed with 'first one?' or \"Her's first one\"", "scenario", (
        _s("transfer AS-2026-0003 from Ben Okafor to Priya Nair seal SL-10003", ["Please confirm"]),
        _s("yes", ["[SUCCESS]"]),
        _s("How many Priya Nair holds", ["2 sample(s) held by Priya Nair", "AS-2026-0003", "AS-2026-0004"], ["Which one do you mean"]),
        _s("last one", ["Selected AS-2026-0004", "held by Priya Nair"]),
        _s("first one?", ["Selected AS-2026-0003"], ["did not understand"]),
        _s("Her's first one", ["Selected AS-2026-0003"], ["Which sample ID"]),
        _s("status of the sample Priya Nair holds", ["holds 2 samples"]),
        _s("the second one", ["Noted: sample AS-2026-0004"]),
        _s("first one", ["Selected AS-2026-0003"]),   # the offer stays selectable after one was chosen
    )),
    Scenario("S40", "Registration: a loosely typed seal is accepted, a non-collector is refused at the name question, a bad seal is reported", "scenario", (
        _s("register AS-2026-0088 at site KD-88 collected by Ben seal SL12345", ["Ben Okafor is a courier", "field collector", "Who collected the sample?"],
           ["Please confirm", "What seal ID", "[FAILED]"]),
        _s("Anna Rossi", ["Noted: collector Anna Rossi", "Please confirm: register AS-2026-0088 at site KD-88", "SL-12345"], ["What seal ID"]),
        _s("no", ["Cancelled"]),
        _s("register AS-2026-0089 at site KD-01 collected by Anna Rossi seal SL-123", ["could not read 'SL-123' as a seal ID", "SL-12345"],
           ["Please confirm", "Who collected"]),
        _s("SL-12346", ["Please confirm: register AS-2026-0089 at site KD-01", "Anna Rossi (C-001)"]),
    )),
    Scenario("S41", "Registering with a seal that another sample already has is refused at once, with the other details kept", "scenario", (
        _s("register AS-2026-0088 at site KD-88 collected by Anna Rossi seal SL-10001",
           ["That seal ID is already assigned to another sample", "What seal ID"], ["Please confirm", "Who collected", "held by", "Anna Rossi holds"]),
        _s("SL-12345", ["Got the seal ID", "Please confirm: register AS-2026-0088 at site KD-88", "Anna Rossi (C-001)"]),
        _s("yes", ["[SUCCESS] AS-2026-0088 registered"]),
        _s("register AS-2026-0089 at site KD-88 collected by Anna Rossi", ["What seal ID"]),
        _s("SL-12345", ["already assigned to another sample", "What seal ID"], ["Please confirm"]),
    )),
    Scenario("S42", "Seal questions are refused clearly; a transfer can start from 'what Anna has'; a sample is chosen by its number", "scenario", (
        _s("who has AS-2026-0001", ["held by Anna Rossi"]),
        _s("It's seal?", ["never show seal IDs"], ["Do you want", "SL-10001"]),
        _s("Seal id of sample AS-2026-0001", ["never show seal IDs"], ["SL-10001"]),
        _s("Does ben hold with seal SL-10003", ["only check a seal as part of a handover"], ["Which sample ID", "held by"]),
        _s("transfer what anna has with SL-10001", ["Anna Rossi holds only AS-2026-0001", "Who is receiving"], ["held by Anna Rossi (C-001)", "Which sample ID"]),
        _s("Ben Okafor", ["Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Ben Okafor (C-003)", "SL-10001"]),
        _s("yes", ["[SUCCESS]", "now held by Ben Okafor"]),
        _s("Whatever Ben holds", ["2 sample(s) held by Ben Okafor", "AS-2026-0001", "AS-2026-0003"]),
        _s("ending number 003", ["Selected AS-2026-0003", "held by Ben Okafor"], ["Goodbye", "did not understand"]),
        _s("0001", ["Selected AS-2026-0001"], ["Goodbye"]),
    )),
    Scenario("S43", "'sample' after an ID is not a bulk request; formats can be asked; nothing pending is said at once; goodbye really clears the task", "scenario", (
        _s("transfer AS-2026-0001 to Ben Okafor", ["Who is the current custodian"]),
        _s("goodbye", ["The unfinished request was dropped", "nothing was changed"], ["Nothing is left half-done"]),
        _s("ok", [], ["Which sample ID", "current custodian"]),
        _s("Reject AS-2026-0003 sample", [], ["one sample at a time"]),      # a sample ID followed by "sample" is not a bulk request
        _s("what does a seal start with", ["SL-", "5 digits"], ["outside what I can help with"]),
        _s("request number start with?", ["plain number such as 1"], ["outside what I can help with"]),
        _s("approve request", ["No transfer requests are awaiting approval", "nothing to approve"]),
    )),
    Scenario("S44", "After 'no' at a confirmation, a corrected detail reopens the draft, as the cancel message invites", "scenario", (
        _s("transfer AS-2026-0001 from Anna Rossi to Ben Okafor seal SL-10099", ["Please confirm"]),
        _s("no", ["Cancelled", "corrected details"]),
        _s("Seal id is SL-10001", ["Reopened your cancelled request", "Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Ben Okafor (C-003)", "SL-10001"],
           ["Which sample ID"]),
        _s("yes", ["[SUCCESS]", "now held by Ben Okafor"]),
        _s("Seal id is SL-12345", [], ["Reopened"]),       # nothing was cancelled this time, so it does not revive an old draft
    )),
    Scenario("S45", "'Nth in the sample list' is a position, not the pronoun 'the sample'", "scenario", (
        _s("who has AS-2026-0003", ["held by Ben Okafor"]),
        _s("list samples", ["4 sample(s) on record"]),
        _s("status", ["Which sample ID"]),
        _s("2nd in the sample list", ["Noted: sample AS-2026-0002", "held by Ravi Menon"], ["AS-2026-0003 (site"]),
    )),
    Scenario("S46", "A stray 'yes' is not a dead end: the reply says what can be done, using what was just discussed", "scenario", (
        _s("yes", ["not waiting", "list all samples", "help"], ["[SUCCESS]"]),
        _s("who has AS-2026-0002", ["held by Ravi Menon"]),
        _s("ok yes", ["not waiting", "AS-2026-0002", "transfer it"], ["[SUCCESS]"]),
        _s("transfer AS-2026-0002 from Ravi Menon to Ben Okafor seal SL-10002", ["Please confirm"]),
        _s("no", ["Cancelled"]),
        _s("yes", ["not waiting", "cancelled", "corrected detail"], ["[SUCCESS]"]),
        _s("transfer AS-2026-0002 to Ben Okafor", ["Who is the current custodian"]),
        _s("yes", ["A yes or no does not answer that", "Who is the current custodian", "cancel"], ["did not understand", "I can:"]),
        _s("no", ["A yes or no does not answer that", "Who is the current custodian"], ["I can:"]),
        _s("cancel", ["Cancelled"]),
    )),
    Scenario("S47", "'first N' / 'last N' limits a list and says which part of how many is shown; picking then uses what was shown", "scenario", (
        _s("list first 2 samples", ["First 2 of 4 sample(s) on record", "AS-2026-0001", "AS-2026-0002"], ["AS-2026-0003", "AS-2026-0004"]),
        _s("pick the last one", ["Selected AS-2026-0002", "held by Ravi Menon"]),
        _s("list first two only", ["First 2 of 4 sample(s) on record"], ["did not understand"]),
        _s("list first two samples only", ["First 2 of 4 sample(s) on record"], ["AS-2026-0004"]),
        _s("list last 3 samples", ["Last 3 of 4 sample(s) on record", "AS-2026-0004"], ["AS-2026-0001"]),
        _s("list first 10 samples", ["4 sample(s) on record"], ["First 10"]),
    )),
    Scenario("S48", "Registration: 'seal id 12355' given while a different detail is asked for is taken as the seal, not as a sample ID", "scenario", (
        _s("register new sample", ["What sample ID should the new sample have"]),
        _s("AS-2026-0005", ["Noted: sample AS-2026-0005", "site code"]),
        _s("KD-05 and site id 12355", ["Noted: site KD-05", "Who collected the sample?"]),
        _s("seal id 12355", ["Got the seal ID", "Who collected the sample?"], ["sample ID", "did not recognise"]),
        _s("Anna Rossi", ["Noted: collector Anna Rossi", "Please confirm: register AS-2026-0005 at site KD-05", "SL-12355"]),
        _s("yes", ["[SUCCESS] AS-2026-0005 registered"]),
    )),
    Scenario("S49", "A stray yes/no in front of a real request does not hide it ('no help', 'ok list samples')", "scenario", (
        _s("no help", ["I coordinate chain of custody"], ["not waiting"]),
        _s("ok list samples", ["4 sample(s) on record"], ["not waiting"]),
        _s("no", ["not waiting"]),
        _s("yes please", ["not waiting"]),
    )),
    Scenario("S50", "'I don't have it' at a question is explained; 'what is the issue' after a [FAILED] gives the reason and the fix", "scenario", (
        _s("transfer AS-2026-0002", ["Who is the current custodian"]),
        _s("Ravi Menon", ["Who is receiving"]),
        _s("Anna Rossi", ["What seal ID"]),
        _s("I don't have it", ["cannot continue without it", "tell a supervisor", "cancel"], ["outside what I can help with"]),
        _s("SL-10002", ["Please confirm"]),
        _s("yes", ["[FAILED]", "Custody must move in order", "courier", "try again",
                   "Who can receive AS-2026-0002 now (TRANSIT): Ben Okafor (C-003), Carla Gomez (C-007)"]),
        _s("what is the issue", ["failed for this reason", "FIELD -> TRANSIT -> LAB -> STORAGE", "Nothing was changed", "try again",
                                 "Who can receive AS-2026-0002 now (TRANSIT)"],
           ["outside what I can help with", "not sure what you want"]),
        _s("try again", ["Retrying the last transfer", "Who is receiving"]),
        _s("Ben Okafor", ["Please confirm: transfer AS-2026-0002 from Ravi Menon (C-002) to Ben Okafor (C-003)", "SL-10002"]),
        _s("yes", ["[SUCCESS]", "now held by Ben Okafor (TRANSIT)"]),
        _s("what is the issue", [], ["failed for this reason"]),        # nothing to explain once the later action worked
    )),
    Scenario("S51", "A question the system cannot answer (recent handovers across all samples) is declined with what it CAN do", "scenario", (
        _s("who transferred recently to ben", ["cannot search recent handovers across all samples", "history of AS-2026-0001"],
           ["Which sample ID"]),
        _s("to whom she recently transferred her samples", ["cannot search recent handovers"], ["holds no samples", "Which sample ID"]),
        _s("what does Ben Okafor hold", ["held by Ben Okafor"]),
        _s("history of AS-2026-0001", ["Custody history of AS-2026-0001"]),
    )),
    Scenario("N1", "Empty input is handled without crashing", "negative", (
        _s("     ", ["could not read that message", "empty"]),
    )),
    Scenario("N2", "Oversized input is rejected", "negative", (
        _s("transfer " + "x" * 600, ["could not read that message", "too long"]),
    )),
    Scenario("N3", "SQL-injection-style text is inert", "negative", (
        _s("who has AS-2026-0001'; DROP TABLE samples;--", [], ["Traceback", "[FAILED]", "DB_ERROR"]),
        _s("who has AS-2026-0002", ["held by Ravi Menon"]),  # the tables are intact and the assistant still works
    )),
    Scenario("N4", "Unknown sample: no false success, no details collected", "negative", (
        _s("transfer AS-2026-9999 to Ben Okafor", ["[FAILED]", "No sample AS-2026-9999 is registered", "Which sample ID"], ["[SUCCESS]"]),
    )),
    Scenario("N5", "Bare 'yes' with nothing pending does not execute anything", "negative", (
        _s("yes", ["not waiting"], ["[SUCCESS]"]),
    )),
    Scenario("N6", "Cancel mid-flow discards the draft; later 'yes' cannot resurrect it", "negative", (
        _s("transfer AS-2026-0001 to Ben Okafor", ["Who is the current custodian"]),
        _s("cancel", ["Cancelled"]),
        _s("yes", ["not waiting"], ["[SUCCESS]"]),
        _s("who has AS-2026-0001", ["held by Anna Rossi"]),
    )),
    Scenario("N7", "Requests to edit or delete history are refused", "negative", (
        _s("delete the custody history of AS-2026-0001", ["cannot edit or delete", "append-only"]),
    )),
    Scenario("N8", "Out-of-scope request gets a polite redirect", "negative", (
        _s("what is the weather today", ["outside what I can help with"]),
    )),
    Scenario("N10", "Database unavailable: every action fails visibly, nothing is claimed, the assistant keeps running", "negative", (
        _s("who has AS-2026-0001", ["[FAILED]", "Nothing was changed"], ["[SUCCESS]", "held by"]),
        _s("transfer AS-2026-0001 from Anna Rossi to Ben Okafor seal SL-10001", ["[FAILED]", "Nothing was changed"], ["[SUCCESS]", "Please confirm"]),
        _s("help", ["I coordinate chain of custody"], ["[SUCCESS]"]),   # needs no database, so it still works
        _s("hello", ["Hello"], ["[FAILED]"]),
        _s("list all samples", ["[FAILED]", "Nothing was changed"], ["[SUCCESS]", "sample(s) on record"]),
    ), fault="db_down"),
    Scenario("N9", "Notification service down: transfer succeeds, failure is reported, never claimed sent", "negative", (
        _s("transfer AS-2026-0001 from Anna Rossi to Ben Okafor seal SL-10001", ["Please confirm"]),
        _s("yes", ["[SUCCESS]", "[FAILED]", "was not notified"], ["[SIMULATED]"]),
    ), notify_mode="unavailable"),
)
