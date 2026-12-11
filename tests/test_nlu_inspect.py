"""scripts/nlu_inspect.py: the demo/debug view of NLU.parse (builtin mode only, so no model or network is needed)."""

import importlib.util
import io
import json
import unittest

import helpers

_spec = importlib.util.spec_from_file_location("nlu_inspect", helpers.ROOT / "scripts" / "nlu_inspect.py")
nlu_inspect = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nlu_inspect)


def run(*argv, stdin=""):
    out = io.StringIO()
    code = nlu_inspect.main(list(argv), stdin=io.StringIO(stdin), stdout=out)
    return code, out.getvalue()


class NluInspectTests(unittest.TestCase):
    def test_json_shows_masked_text_intent_and_entities(self):
        code, out = run("--json", "transfer AS-2026-0001 from Anna Rossi to Ben Okafor seal SL-10001")
        info = json.loads(out)
        self.assertEqual(0, code)
        self.assertEqual("transfer SAMPLEID from PERSON to PERSON seal SEALID", info["masked"])
        self.assertEqual("transfer_custody", info["intent"])
        self.assertEqual(["AS-2026-0001"], info["entities"]["sample_ids"])
        self.assertEqual([("C-001", "from"), ("C-003", "to")],
                         [(m["id"], m["role_cue"]) for m in info["entities"]["custodians"]])
        self.assertNotIn("Anna", info["masked"])   # names never reach the text a model would see

    def test_rule_decisions_are_labelled_as_rules(self):
        info = json.loads(run("--json", "delete the history of AS-2026-0002")[1])
        self.assertEqual(("modify_history", "rule"), (info["intent"], info["decided_by"]))

    def test_first_ordinal_is_shown_even_though_it_is_zero(self):
        info = json.loads(run("--json", "the first one")[1])
        self.assertEqual(0, info["entities"]["ordinal"])

    def test_messages_can_come_from_stdin_and_text_output_is_readable(self):
        code, out = run(stdin="who has AS-2026-0001\n\nhello\n")
        self.assertEqual(0, code)
        self.assertEqual(2, out.count("message :"))
        self.assertIn("intent  : get_status", out)

    def test_invalid_input_is_reported_not_raised(self):
        code, out = run("--json", "x" * 600)
        self.assertEqual(1, code)
        self.assertIn("too long", json.loads(out)["error"])


if __name__ == "__main__":
    unittest.main()
