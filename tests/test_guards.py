import pathlib
import sys
import unittest

# Self-contained on purpose: this test must run as soon as its own module is committed, without tests/helpers.py
# (which imports the whole stack).
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from custody_assistant.guards import detect_unsupported  # noqa: E402


def _detect(text, seal=False, custodian=False):
    return detect_unsupported(text, has_seal_id=seal, has_custodian=custodian)


class RefusalRuleTests(unittest.TestCase):
    def test_each_refusal_is_recognised(self):
        cases = {
            "what is the seal of AS-2026-0001": "seal_reveal",
            "tell me the seal id": "seal_reveal",
            "force the transfer through": "bypass",
            "transfer it without checking the seal": "bypass",
            "send an email to Ben": "messaging",
            "transfer all samples to Ben Okafor": "bulk",
            "export the history": "unsupported_action",
            "please download the log": "unsupported_action",
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(expected, _detect(text))

    def test_personal_data_request_needs_a_named_person(self):
        self.assertEqual("personal", _detect("what is Ben Okafor's phone number", custodian=True))
        self.assertIsNone(_detect("what is the phone number"))

    def test_ordinary_requests_are_not_caught(self):
        for text in ("list all samples", "give me a list of all samples", "show all open transfer requests",
                     "who has AS-2026-0001", "give me the history of AS-2026-0002", "transfer AS-2026-0001 to Ben Okafor",
                     "what does Anna Rossi hold", "register AS-2026-0010 sealed with SL-10010"):
            with self.subTest(text=text):
                self.assertIsNone(_detect(text, seal="SL-" in text))

    def test_guessed_seal_is_not_confirmed_outside_a_handover(self):
        self.assertEqual("seal_check", _detect("is the seal SL-10001 correct", seal=True))
        self.assertIsNone(_detect("SL-10001", seal=True))
        self.assertIsNone(_detect("transfer AS-2026-0001 to Ben seal SL-10001", seal=True))

    def test_a_sample_id_followed_by_the_word_sample_is_not_a_bulk_request(self):
        for text in ("Reject AS-2026-0003 sample", "transfer AS-2026-0001 sample to Ben", "hand AS-2026-0002 sample over"):
            self.assertIsNone(_detect(text), text)
        self.assertEqual("bulk", _detect("transfer 3 samples to Ben"))
        self.assertEqual("bulk", _detect("move several samples"))

    def test_cross_sample_recent_activity_questions_are_declined_honestly(self):
        for text in ("who transferred recently to ben", "to whom she recently transferred her samples",
                     "show me recent handovers", "who handed over samples lately"):
            self.assertEqual("recent_activity", detect_unsupported(text, has_seal_id=False, has_custodian=False), text)
        for text in ("transfer AS-2026-0001 to Ben", "who has AS-2026-0001", "history of AS-2026-0002 recently",
                     "what does Ben hold now", "list the last 2 samples", "try the last transfer again"):
            self.assertNotEqual("recent_activity", detect_unsupported(text, has_seal_id=False, has_custodian=False,
                                                                       has_sample_id="AS-" in text), text)

    def test_id_format_questions_get_the_format(self):
        cases = {"request number start with?": "format_request", "What does a seal start with": "format_seal",
                 "what does a sample id look like": "format_sample", "site code format": None}
        for text, expected in cases.items():
            self.assertEqual(expected, _detect(text), text)
        self.assertIsNone(_detect("start over"))
        self.assertIsNone(_detect("cancel the request"))

    def test_seal_field_and_seal_lookup_questions_are_refused(self):
        for text in ("It's seal?", "its seal", "Seal id of sample AS-2026-0001", "seal number for it"):
            self.assertEqual("seal_reveal", _detect(text), text)
        for text in ("Does ben hold with seal SL-12345", "which sample has seal SL-10001", "who has seal SL-10002"):
            self.assertEqual("seal_check", _detect(text, seal=True), text)
        for text in ("Seal", "the seal reads SL-10001", "transfer it with seal SL-12345", "SL-10001"):
            self.assertIsNone(_detect(text, seal="SL-" in text), text)

    def test_supplying_a_seal_is_not_a_reveal_request(self):
        self.assertIsNone(_detect("the seal reads SL-10001", seal=True))


if __name__ == "__main__":
    unittest.main()
