"""The conversation manager tested ALONE: the language layer and the tools are replaced by small fakes.

Nothing here touches SQLite, the rules, the classifier or a model. The only collaborators are the agreed interfaces:
``nlu.parse(text, custodians) -> Parse``, the tool methods returning ``ToolResult``, and ``nlg`` (which needs only
models.py). This shows dialogue.py can be built and tested without waiting for anyone else's module.
"""

import pathlib
import sys
import unittest

# Deliberately NOT `import helpers`: that builds a real database and tools, which this file must not need.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from custody_assistant.dialogue import DialogueSession  # noqa: E402
from custody_assistant.models import Custodian, CustodianMention, ToolResult, ToolStatus  # noqa: E402
from custody_assistant.nlu import Entities, Parse  # noqa: E402

ANNA = Custodian("C-001", "Anna Rossi", "COLLECTOR")
BEN = Custodian("C-003", "Ben Okafor", "COURIER")


def _mention(custodian: Custodian) -> CustodianMention:
    return CustodianMention(custodian.custodian_id, (custodian.custodian_id,), None, custodian.name.split()[0])


def _parse(text, intent="out_of_scope", confidence=0.95, polarity=None, entity_only=False, **entities) -> Parse:
    return Parse(text=text, masked=text, intent=intent, confidence=confidence, source="rule", coverage=1.0, ranked=(),
                 entities=Entities(**entities), polarity=polarity, entity_only=entity_only)


class FakeNLU:
    """Returns a prepared Parse for each message, so the test controls exactly what the language layer 'understood'."""

    mode = "llm_only"
    has_model = True

    def __init__(self, parses: dict[str, Parse]):
        self._parses = parses

    def parse(self, raw_text, custodians):
        return self._parses[raw_text]


class FakeTools:
    """Records every call and returns the result it was given, so the test can assert what was (not) executed."""

    def __init__(self, transfer_result: ToolResult):
        self.calls: list[str] = []
        self._transfer_result = transfer_result

    def custodian_directory(self):
        return ToolResult(ToolStatus.SUCCESS, "custodian_directory", "OK", "ok", {"custodians": [ANNA, BEN]})

    def get_status(self, sample_id):
        self.calls.append("get_status")
        return ToolResult(ToolStatus.SUCCESS, "get_status", "OK", "ok", {
            "sample_id": sample_id, "site_code": "KD-07", "stage": "FIELD", "sample_status": "ACTIVE",
            "custodian_id": "C-001", "custodian_name": "Anna Rossi", "event_count": 1, "pending_request_id": None})

    def check_seal_available(self, seal_id):
        return ToolResult(ToolStatus.SUCCESS, "check_seal_available", "OK", "free")

    # The rest of the tool interface that dialogue.py expects. Together with the methods above this is the whole contract
    # between the conversation manager and the tool layer; a test that calls one of these by accident fails loudly.
    def _unexpected(self, name):
        raise AssertionError(f"{name} was not expected in this test")

    def register_sample(self, *args):
        self._unexpected("register_sample")

    def decide_request(self, *args):
        self._unexpected("decide_request")

    def get_history(self, *args):
        self._unexpected("get_history")

    def list_samples(self, *args):
        self._unexpected("list_samples")

    def list_pending(self):
        return ToolResult(ToolStatus.SUCCESS, "list_pending", "OK", "none", {"requests": []})

    def transfer_custody(self, sample_id, from_id, to_id, seal_id, new_seal_id=None, seal_damaged=False):
        self.calls.append(f"transfer_custody({sample_id}, {from_id}, {to_id}, {seal_id}, {new_seal_id})")
        return self._transfer_result


SUCCESS = ToolResult(ToolStatus.SUCCESS, "transfer_custody", "TRANSFERRED", "moved", {
    "sample_id": "AS-2026-0001", "receiver_name": "Ben Okafor", "stage": "TRANSIT", "resealed": False,
    "notification": {"status": "SIMULATED", "code": "NOTIFY_SIMULATED", "message": "Notification was simulated."}})
REFUSED = ToolResult(ToolStatus.FAILED, "transfer_custody", "SEAL_MISMATCH", "The seal ID presented does not match the seal on record.",
                     {"sample_id": "AS-2026-0001", "incident_logged": True, "violations": [("SEAL_MISMATCH", "The seal ID presented does not match the seal on record.")]})

PARSES = {
    "start": _parse("start", "transfer_custody", sample_ids=("AS-2026-0001",)),
    "Anna": _parse("Anna", "transfer_custody", entity_only=True, custodians=(_mention(ANNA),)),
    "Ben": _parse("Ben", "transfer_custody", entity_only=True, custodians=(_mention(BEN),)),
    "SL-10001": _parse("SL-10001", "transfer_custody", entity_only=True, seal_ids=("SL-10001",)),
    "yes": _parse("yes", "help", confidence=0.2, polarity="yes"),
    "no": _parse("no", "help", confidence=0.2, polarity="no"),
}


def _session(transfer_result: ToolResult = SUCCESS):
    tools = FakeTools(transfer_result)
    return DialogueSession(tools, FakeNLU(PARSES)), tools


def _collect_details(session):
    """Walk the conversation up to the confirmation question."""
    return [session.handle(text).text for text in ("start", "Anna", "Ben", "SL-10001")]


class DialogueAloneTests(unittest.TestCase):
    def test_details_are_asked_one_at_a_time_and_nothing_runs_before_yes(self):
        session, tools = _session()
        replies = _collect_details(session)
        self.assertIn("current custodian", replies[0])
        self.assertIn("receiving", replies[1])
        self.assertIn("seal", replies[2].lower())
        self.assertIn("Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Ben Okafor (C-003)", replies[3])
        self.assertFalse([c for c in tools.calls if c.startswith("transfer_custody")], "nothing may be executed before yes")

    def test_yes_executes_once_with_the_collected_details_and_reports_success_from_the_result(self):
        session, tools = _session()
        _collect_details(session)
        reply = session.handle("yes").text
        self.assertEqual(["transfer_custody(AS-2026-0001, C-001, C-003, SL-10001, None)"],
                         [c for c in tools.calls if c.startswith("transfer_custody")])
        self.assertIn("[SUCCESS]", reply)
        self.assertIn("[SIMULATED]", reply)

    def test_a_refused_result_is_never_reported_as_success(self):
        session, _tools = _session(REFUSED)
        _collect_details(session)
        reply = session.handle("yes").text
        self.assertIn("[FAILED]", reply)
        self.assertIn("No change was made", reply)
        self.assertNotIn("[SUCCESS]", reply)

    def test_no_cancels_without_calling_the_tool(self):
        session, tools = _session()
        _collect_details(session)
        reply = session.handle("no").text
        self.assertIn("Cancelled", reply)
        self.assertFalse([c for c in tools.calls if c.startswith("transfer_custody")])

    def test_an_unreadable_directory_fails_visibly_and_changes_nothing(self):
        session, tools = _session()
        tools.custodian_directory = lambda: ToolResult(ToolStatus.FAILED, "custodian_directory", "DB_ERROR",
                                                       "The custody database is unavailable or returned an error. Nothing was changed.")
        reply = session.handle("start").text
        self.assertIn("[FAILED]", reply)
        self.assertIn("Nothing was changed", reply)
        self.assertEqual([], tools.calls)


if __name__ == "__main__":
    unittest.main()
