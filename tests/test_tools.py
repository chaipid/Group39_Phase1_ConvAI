import sqlite3
import unittest

import helpers
from custody_assistant.models import Custodian, ToolResult, ToolStatus
from custody_assistant.tools import CustodyTools


class RegisterTests(unittest.TestCase):
    def setUp(self):
        self.conn, self.tools = helpers.make_tools()

    def test_register_success_creates_first_event(self):
        r = self.tools.register_sample("AS-2026-0010", "KD-01", "C-001", "SL-10010")
        self.assertEqual(ToolStatus.SUCCESS, r.status)
        events = self.tools.get_history("AS-2026-0010").data["events"]
        self.assertEqual(1, len(events))
        self.assertIsNone(events[0]["from_name"])

    def test_duplicate_sample_and_seal_rejected(self):
        self.assertEqual("DUPLICATE_SAMPLE", self.tools.register_sample("AS-2026-0001", "KD-01", "C-001", "SL-10010").code)
        self.assertEqual("SEAL_IN_USE", self.tools.register_sample("AS-2026-0010", "KD-01", "C-001", "SL-10001").code)

    def test_seal_availability_check_agrees_with_registration(self):
        self.assertEqual(("SUCCESS", "OK"), (self.tools.check_seal_available("SL-10010").status.value, self.tools.check_seal_available("SL-10010").code))
        self.assertEqual("SEAL_IN_USE", self.tools.check_seal_available("SL-10001").code)       # a seeded sample's seal
        self.assertEqual("INVALID_INPUT", self.tools.check_seal_available("SL-1").code)
        self.assertEqual("INVALID_INPUT", self.tools.check_seal_available(None).code)           # a system boundary: no trust in callers
        self.assertEqual(ToolStatus.SUCCESS, self.tools.register_sample("AS-2026-0010", "KD-01", "C-001", "SL-10010").status)
        self.assertEqual("SEAL_IN_USE", self.tools.check_seal_available("SL-10010").code)       # now taken by the sample just registered

    def test_list_samples_can_be_limited_from_either_end(self):
        everything = self.tools.list_samples().data
        self.assertEqual((4, None), (everything["total"], everything["limit"]))
        first = self.tools.list_samples(None, 2).data
        self.assertEqual(["AS-2026-0001", "AS-2026-0002"], [s["sample_id"] for s in first["samples"]])
        last = self.tools.list_samples(None, 2, True).data
        self.assertEqual(["AS-2026-0003", "AS-2026-0004"], [s["sample_id"] for s in last["samples"]])
        self.assertEqual(4, len(self.tools.list_samples(None, 50).data["samples"]))     # more than exist: everything
        for bad in (0, -1, 101, "2", True):
            self.assertEqual("INVALID_INPUT", self.tools.list_samples(None, bad).code, bad)

    def test_only_collectors_can_register(self):
        self.assertEqual("INVALID_COLLECTOR", self.tools.register_sample("AS-2026-0010", "KD-01", "C-003", "SL-10010").code)

    def test_invalid_formats_rejected_before_database(self):
        for args in (("bad", "KD-01", "C-001", "SL-10010"), ("AS-2026-0010", "x", "C-001", "SL-10010"),
                     ("AS-2026-0010", "KD-01", "anna", "SL-10010"), ("AS-2026-0010", "KD-01", "C-001", "seal")):
            r = self.tools.register_sample(*args)
            self.assertEqual(("FAILED", "INVALID_INPUT"), (r.status.value, r.code), args)


class TransferTests(unittest.TestCase):
    def setUp(self):
        self.conn, self.tools = helpers.make_tools()

    def test_successful_transfer_updates_holder_stage_and_chain(self):
        r = self.tools.transfer_custody("AS-2026-0001", "C-001", "C-003", "SL-10001")
        self.assertEqual(ToolStatus.SUCCESS, r.status)
        status = self.tools.get_status("AS-2026-0001").data
        self.assertEqual(("C-003", "TRANSIT", 2), (status["custodian_id"], status["stage"], status["event_count"]))

    def test_notification_is_reported_as_simulated(self):
        r = self.tools.transfer_custody("AS-2026-0001", "C-001", "C-003", "SL-10001")
        self.assertEqual("SIMULATED", r.data["notification"]["status"])

    def test_notifier_exception_does_not_undo_or_hide(self):
        class Exploding:
            def send(self, receiver: Custodian, text: str) -> ToolResult:
                raise RuntimeError("gateway down")

        tools = CustodyTools(self.conn, Exploding())
        r = tools.transfer_custody("AS-2026-0001", "C-001", "C-003", "SL-10001")
        self.assertEqual(ToolStatus.SUCCESS, r.status)
        self.assertEqual("FAILED", r.data["notification"]["status"])

    def test_rejections_change_nothing_and_log_incidents(self):
        before = self.conn.execute("SELECT COUNT(*) FROM custody_events").fetchone()[0]
        for args, code in ((("AS-2026-0001", "C-002", "C-003", "SL-10001"), "CUSTODIAN_MISMATCH"),
                           (("AS-2026-0001", "C-001", "C-003", "SL-10009"), "SEAL_MISMATCH"),
                           (("AS-2026-0001", "C-001", "C-004", "SL-10001"), "STAGE_ORDER")):
            r = self.tools.transfer_custody(*args)
            self.assertEqual((ToolStatus.FAILED, code), (r.status, r.code))
        self.assertEqual(before, self.conn.execute("SELECT COUNT(*) FROM custody_events").fetchone()[0])
        self.assertEqual(3, self.conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0])

    def test_unknown_sample_and_bad_ids(self):
        self.assertEqual("NOT_FOUND", self.tools.transfer_custody("AS-2026-9999", "C-001", "C-003", "SL-10001").code)
        self.assertEqual("INVALID_INPUT", self.tools.transfer_custody("x'; DROP TABLE samples;--", "C-001", "C-003", "SL-10001").code)
        self.assertEqual(4, self.conn.execute("SELECT COUNT(*) FROM samples").fetchone()[0])

    def test_reseal_replaces_seal_and_old_seal_stops_working(self):
        self.tools.transfer_custody("AS-2026-0001", "C-001", "C-003", "SL-10001", new_seal_id="SL-20001")
        stale = self.tools.transfer_custody("AS-2026-0001", "C-003", "C-004", "SL-10001")
        self.assertEqual("SEAL_MISMATCH", stale.code)
        fresh = self.tools.transfer_custody("AS-2026-0001", "C-003", "C-004", "SL-20001")
        self.assertEqual(ToolStatus.SUCCESS, fresh.status)

    def test_new_seal_already_used_is_rejected(self):
        r = self.tools.transfer_custody("AS-2026-0001", "C-001", "C-003", "SL-10001", new_seal_id="SL-10002")
        self.assertEqual("NEW_SEAL_IN_USE", r.code)

    def test_seal_id_is_never_returned_by_status_or_history(self):
        blob = repr(self.tools.get_status("AS-2026-0001").data) + repr(self.tools.get_history("AS-2026-0001").data)
        self.assertNotIn("SL-10001", blob)


class ApprovalTests(unittest.TestCase):
    def setUp(self):
        self.conn, self.tools = helpers.make_tools()
        self.pending = self.tools.transfer_custody("AS-2026-0004", "C-004", "C-005", "SL-10004")

    def test_storage_transfer_is_pending_and_custody_unchanged(self):
        self.assertEqual(ToolStatus.PENDING_APPROVAL, self.pending.status)
        self.assertEqual("C-004", self.tools.get_status("AS-2026-0004").data["custodian_id"])

    def test_second_request_for_same_sample_is_blocked(self):
        again = self.tools.transfer_custody("AS-2026-0004", "C-004", "C-005", "SL-10004")
        self.assertEqual("PENDING_EXISTS", again.code)

    def test_only_supervisors_decide(self):
        r = self.tools.decide_request(1, "C-003", True)
        self.assertEqual("NOT_AUTHORIZED", r.code)
        self.assertEqual("C-004", self.tools.get_status("AS-2026-0004").data["custodian_id"])

    def test_supervisor_approval_moves_custody_once(self):
        r = self.tools.decide_request(1, "C-006", True)
        self.assertEqual(ToolStatus.SUCCESS, r.status)
        self.assertEqual("C-005", self.tools.get_status("AS-2026-0004").data["custodian_id"])
        self.assertEqual("ALREADY_DECIDED", self.tools.decide_request(1, "C-006", True).code)

    def test_rejection_keeps_custody(self):
        r = self.tools.decide_request(1, "C-006", False)
        self.assertEqual("REQUEST_REJECTED", r.code)
        self.assertEqual("C-004", self.tools.get_status("AS-2026-0004").data["custodian_id"])

    def test_request_invalid_at_approval_time_is_closed_not_applied(self):
        self.conn.execute("UPDATE samples SET status = 'COMPROMISED' WHERE sample_id = 'AS-2026-0004'")
        r = self.tools.decide_request(1, "C-006", True)
        self.assertEqual(("FAILED", "SAMPLE_LOCKED"), (r.status.value, r.code))
        self.assertEqual("C-004", self.tools.get_status("AS-2026-0004").data["custodian_id"])
        self.assertEqual("ALREADY_DECIDED", self.tools.decide_request(1, "C-006", True).code)

    def test_bad_request_numbers(self):
        for bad in (0, -1, True, "1"):
            self.assertEqual("INVALID_INPUT", self.tools.decide_request(bad, "C-006", True).code)
        self.assertEqual("NOT_FOUND", self.tools.decide_request(99, "C-006", True).code)


class ListSamplesTests(unittest.TestCase):
    def setUp(self):
        self.conn, self.tools = helpers.make_tools()

    def test_lists_every_sample_without_seals(self):
        r = self.tools.list_samples()
        self.assertEqual(["AS-2026-0001", "AS-2026-0002", "AS-2026-0003", "AS-2026-0004"], [x["sample_id"] for x in r.data["samples"]])
        self.assertNotIn("SL-1", repr(r.data))

    def test_filter_by_holder(self):
        r = self.tools.list_samples("C-001")
        self.assertEqual(["AS-2026-0001"], [x["sample_id"] for x in r.data["samples"]])
        self.assertEqual("Anna Rossi", r.data["holder_name"])
        self.assertEqual([], self.tools.list_samples("C-006").data["samples"])  # a supervisor holds nothing

    def test_bad_or_unknown_holder_is_rejected(self):
        self.assertEqual("INVALID_INPUT", self.tools.list_samples("anna").code)
        self.assertEqual("NOT_FOUND", self.tools.list_samples("C-099").code)


class IntegrityTests(unittest.TestCase):
    def test_database_error_becomes_failed_result(self):
        conn, tools = helpers.make_tools()
        conn.close()
        r = tools.get_status("AS-2026-0001")
        self.assertEqual(("FAILED", "DB_ERROR"), (r.status.value, r.code))

    def test_sequence_numbers_are_unique_per_sample(self):
        conn, _ = helpers.make_tools()
        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO custody_events (sample_id, seq, to_custodian_id, to_stage, recorded_at)"
                         " VALUES ('AS-2026-0001', 1, 'C-001', 'FIELD', 'now')")


if __name__ == "__main__":
    unittest.main()
