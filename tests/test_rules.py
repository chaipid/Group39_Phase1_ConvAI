import pathlib
import sys
import unittest

# Self-contained on purpose: this test must run as soon as its own module is committed, without tests/helpers.py
# (which imports the whole stack).
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from custody_assistant import rules  # noqa: E402
from custody_assistant.models import Custodian, Sample  # noqa: E402

SAMPLE = Sample("AS-2026-0001", "KD-07", "SL-10001", "C-001", "FIELD", "ACTIVE")
COURIER = Custodian("C-003", "Ben Okafor", "COURIER")
LAB = Custodian("C-004", "Priya Nair", "LAB_TECH")
ARCHIVIST = Custodian("C-005", "Priya Shah", "ARCHIVIST")


def codes(violations):
    return [v.code for v in violations]


class CheckTransferTests(unittest.TestCase):
    def test_valid_transfer_has_no_violations(self):
        self.assertEqual([], rules.check_transfer(SAMPLE, "C-001", "SL-10001", COURIER))

    def test_wrong_custodian(self):
        self.assertEqual(["CUSTODIAN_MISMATCH"], codes(rules.check_transfer(SAMPLE, "C-002", "SL-10001", COURIER)))

    def test_wrong_seal(self):
        self.assertEqual(["SEAL_MISMATCH"], codes(rules.check_transfer(SAMPLE, "C-001", "SL-99999", COURIER)))

    def test_both_mismatches_are_reported_together(self):
        self.assertEqual(["CUSTODIAN_MISMATCH", "SEAL_MISMATCH"],
                         codes(rules.check_transfer(SAMPLE, "C-002", "SL-99999", COURIER)))

    def test_stage_skip(self):
        self.assertEqual(["STAGE_ORDER"], codes(rules.check_transfer(SAMPLE, "C-001", "SL-10001", LAB)))

    def test_no_further_stage_after_storage(self):
        stored = Sample("AS-2026-0001", "KD-07", "SL-10001", "C-005", "STORAGE", "ACTIVE")
        self.assertEqual(["FINAL_STAGE"], codes(rules.check_transfer(stored, "C-005", "SL-10001", COURIER)))

    def test_unknown_or_inactive_receiver(self):
        self.assertEqual(["RECEIVER_UNKNOWN"], codes(rules.check_transfer(SAMPLE, "C-001", "SL-10001", None)))
        inactive = Custodian("C-003", "Ben Okafor", "COURIER", active=False)
        self.assertEqual(["RECEIVER_UNKNOWN"], codes(rules.check_transfer(SAMPLE, "C-001", "SL-10001", inactive)))

    def test_supervisor_cannot_hold_custody(self):
        supervisor = Custodian("C-006", "Meera Rao", "SUPERVISOR")
        self.assertIn("RECEIVER_ROLE", codes(rules.check_transfer(SAMPLE, "C-001", "SL-10001", supervisor)))

    def test_compromised_sample_is_locked(self):
        locked = Sample("AS-2026-0001", "KD-07", "SL-10001", "C-001", "FIELD", "COMPROMISED")
        self.assertIn("SAMPLE_LOCKED", codes(rules.check_transfer(locked, "C-001", "SL-10001", COURIER)))

    def test_messages_never_reveal_the_seal_on_record(self):
        for v in rules.check_transfer(SAMPLE, "C-002", "SL-99999", COURIER):
            self.assertNotIn("SL-10001", v.message)

    def test_only_storage_requires_approval(self):
        self.assertTrue(rules.requires_approval("STORAGE"))
        self.assertFalse(rules.requires_approval("TRANSIT"))


if __name__ == "__main__":
    unittest.main()
