import pathlib
import sys
import re
import unittest

# Self-contained on purpose: this test must run as soon as its own module is committed, without tests/helpers.py
# (which imports the whole stack).
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from custody_assistant import nlg  # noqa: E402

_STATUS_TAG = re.compile(r"\[(?:SUCCESS|SIMULATED|FAILED|PENDING_APPROVAL)\]")


class FixedTextTests(unittest.TestCase):
    """A bracketed status tag may appear in a reply only when a tool result backs it (see nlg.render_result).

    Fixed explanatory text (help, how-to, refusals) must therefore never contain one: the evaluation counts any tag
    without a matching result as an unbacked status claim.
    """

    def test_explanatory_texts_contain_no_status_tags(self):
        texts = {"HELP_TEXT": nlg.HELP_TEXT}
        texts.update({f"HOW_TO[{key}]": value for key, value in nlg.HOW_TO.items()})
        texts.update({f"UNSUPPORTED[{key}]": value for key, value in nlg.UNSUPPORTED.items()})
        for name, text in texts.items():
            self.assertIsNone(_STATUS_TAG.search(text), f"{name} contains a status tag")

    def test_other_fixed_replies_contain_no_status_tags(self):
        replies = [nlg.greeting(), nlg.goodbye(), nlg.goodbye(True), nlg.out_of_scope(), nlg.modify_refused(), nlg.fallback(3),
                   nlg.nothing_pending("AS-2026-0001"), nlg.cannot_provide("seal_id"), nlg.seal_answer(),
                   nlg.seal_in_use(), nlg.seal_without_task(), nlg.nothing_to_decide("approve")]
        for reply in replies:
            self.assertIsNone(_STATUS_TAG.search(reply), reply[:60])


if __name__ == "__main__":
    unittest.main()
