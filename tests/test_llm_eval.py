"""evaluation/run_llm_eval.py: the measurement loop, checked with a fake model (no server, no network)."""

import importlib.util
import json
import unittest

import helpers
from custody_assistant.config import Settings
from custody_assistant.llm_fallback import LLMFallback
from custody_assistant.nlu import NLU

_spec = importlib.util.spec_from_file_location("run_llm_eval", helpers.ROOT / "evaluation" / "run_llm_eval.py")
run_llm_eval = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(run_llm_eval)

WORKLOAD = [
    {"text": "which person is looking after AS-2026-0001 at the moment", "intent": "get_status"},
    {"text": "please approve request 1", "intent": "approve_request"},
]


def always(label):
    """A fake model that answers the same label to everything."""
    return lambda url, headers, body, timeout: json.dumps({"choices": [{"message": {"content": label}}]}).encode()


class LlmEvalLoopTests(unittest.TestCase):
    def setUp(self):
        _, tools = helpers.make_tools()
        self.custodians = tools.custodian_directory().data["custodians"]
        settings = Settings(db_path=":memory:", log_path="x.log", llm_base_url="https://llm.example.test/v1",
                            llm_model="m", llm_allowed_hosts=("llm.example.test",))
        self.llm = LLMFallback(settings, transport=always("get_status"))

    def measure(self, modes, runs=2):
        nlus = {mode: NLU.from_examples(self.llm, mode=mode) for mode in modes}
        return run_llm_eval.evaluate(nlus, WORKLOAD, self.custodians, runs)

    def test_counts_are_kept_per_pass_and_per_mode(self):
        measured = self.measure(["builtin", "llm_only"])
        self.assertEqual([1, 2], [r["run"] for r in measured["per_run"]])
        for r in measured["per_run"]:
            self.assertEqual(2, sum(r["llm_only"][k] for k in ("correct", "wrong", "abstained")))
            self.assertEqual(0, r["llm_consulted"].get("builtin", 0))

    def test_latency_is_recorded_only_for_modes_that_ask_the_model(self):
        measured = self.measure(["builtin", "llm_only"], runs=1)
        self.assertNotIn("builtin", measured["latencies"])
        self.assertEqual(2, len(measured["latencies"]["llm_only"]))   # both messages were sent to the model

    def test_every_miss_is_listed_with_what_was_predicted(self):
        misses = self.measure(["llm_only"], runs=1)["misses"]["llm_only"]
        self.assertEqual(["please approve request 1"], [m["text"] for m in misses])
        self.assertEqual(("approve_request", "get_status", "llm"),
                         (misses[0]["expected"], misses[0]["predicted"], misses[0]["decided_by"]))

    def test_the_offline_classifier_is_measured_without_the_model(self):
        calls = []
        llm = LLMFallback(Settings(db_path=":memory:", log_path="x.log", llm_base_url="https://llm.example.test/v1",
                                   llm_model="m", llm_allowed_hosts=("llm.example.test",)),
                          transport=lambda *a: calls.append(1) or always("help")(*a))
        run_llm_eval.evaluate({"builtin": NLU.from_examples(llm, mode="builtin")}, WORKLOAD, self.custodians, 1)
        self.assertEqual([], calls)


if __name__ == "__main__":
    unittest.main()
