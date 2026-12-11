"""The three intent modes (builtin, hybrid, llm_first) and the guardrails around the model."""

import json
import os
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import helpers
from custody_assistant.config import ConfigError, Settings, load_settings
from custody_assistant.llm_fallback import LLMFallback
from custody_assistant.nlu import NLU


def settings():
    return Settings(db_path=":memory:", log_path="x.log", llm_base_url="https://llm.example.test/v1", llm_model="m",
                    llm_allowed_hosts=("llm.example.test",))


class FakeModel:
    """Transport stand-in that answers with a fixed label (or raises) and counts calls."""

    def __init__(self, label="help", error=None):
        self.label, self.error, self.calls = label, error, 0

    def __call__(self, url, headers, body, timeout):
        self.calls += 1
        if self.error:
            raise self.error
        return json.dumps({"choices": [{"message": {"content": self.label}}]}).encode()


class IntentModeTests(unittest.TestCase):
    def setUp(self):
        _, tools = helpers.make_tools()
        self.custodians = tools.custodian_directory().data["custodians"]

    def nlu(self, mode, model):
        return NLU.from_examples(LLMFallback(settings(), transport=model), mode=mode)

    def test_without_a_model_non_llm_modes_use_the_builtin_classifier(self):
        for mode in ("builtin", "hybrid", "llm_first"):
            nlu = NLU.from_examples(None, mode=mode)
            parse = nlu.parse("who has AS-2026-0001", self.custodians)
            self.assertEqual(("builtin", "get_status", "nb", False), (nlu.mode, parse.intent, parse.source, parse.llm_attempted))

    def test_llm_only_without_a_model_does_not_use_the_classifier(self):
        nlu = NLU.from_examples(None, mode="llm_only")
        parse = nlu.parse("who has AS-2026-0001", self.custodians)
        self.assertEqual(("llm_only", "unclear", "llm", True), (nlu.mode, parse.intent, parse.source, parse.llm_attempted))

    def test_unknown_mode_is_rejected(self):
        with self.assertRaises(ValueError):
            NLU.from_examples(None, mode="magic")

    def test_builtin_mode_never_calls_the_model(self):
        model = FakeModel()
        self.nlu("builtin", model).parse("blorp zzz qwerty", self.custodians)
        self.assertEqual(0, model.calls)

    def test_hybrid_asks_only_when_builtin_is_unsure(self):
        model = FakeModel("help")
        nlu = self.nlu("hybrid", model)
        nlu.parse("who has AS-2026-0001", self.custodians)
        self.assertEqual(0, model.calls)
        self.assertEqual("help", nlu.parse("blorp zzz qwerty", self.custodians).intent)
        self.assertEqual(1, model.calls)

    def test_llm_first_asks_even_when_builtin_is_confident_and_agreement_raises_confidence(self):
        model = FakeModel("get_status")
        parse = self.nlu("llm_first", model).parse("who has AS-2026-0001", self.custodians)
        self.assertEqual((1, "get_status", "llm+nb", True), (model.calls, parse.intent, parse.source, parse.llm_attempted))
        self.assertGreaterEqual(parse.confidence, 0.9)

    def test_llm_first_trusts_the_model_when_it_disagrees(self):
        parse = self.nlu("llm_first", FakeModel("get_history")).parse("who has AS-2026-0001", self.custodians)
        self.assertEqual(("get_history", "llm"), (parse.intent, parse.source))
        self.assertGreaterEqual(parse.confidence, 0.6)

    def test_disputed_approve_or_reject_is_downgraded_so_the_bot_asks_first(self):
        for label in ("approve_request", "reject_request"):
            parse = self.nlu("llm_first", FakeModel(label)).parse("who has AS-2026-0001", self.custodians)
            self.assertEqual(label, parse.intent)
            self.assertLess(parse.confidence, 0.6, label)

    def test_model_refusal_label_does_not_override_a_confident_task(self):
        # The case seen in the lab: "give me history of <valid id>" was refused as an edit request by a 3B model.
        for text, expected in (("give me history of AS-2026-0002", "get_history"), ("who has AS-2026-0001", "get_status"),
                               ("give me history of S-2026-0003", "get_history")):
            parse = self.nlu("llm_first", FakeModel("modify_history")).parse(text, self.custodians)
            self.assertEqual(expected, parse.intent, text)
            self.assertGreaterEqual(parse.confidence, 0.6, text)  # accepted outright: no refusal and no needless question

    def test_moderately_sure_builtin_task_is_asked_about_not_overridden(self):
        nlu = self.nlu("llm_first", FakeModel())
        self.assertEqual(("get_history", 0.5, "nb"), nlu._combine("get_history", 0.5, "modify_history"))
        self.assertEqual(("modify_history", 0.7, "llm"), nlu._combine("get_history", 0.2, "modify_history"))  # too weak to dispute

    def test_genuine_edit_request_is_still_refused(self):
        parse = self.nlu("llm_first", FakeModel("modify_history")).parse("delete the history of AS-2026-0001", self.custodians)
        self.assertEqual(("modify_history", "rule"), (parse.intent, parse.source))  # clearly destructive: decided by rule
        self.assertGreaterEqual(parse.confidence, 0.6)

    def test_model_refusal_wins_when_the_builtin_has_no_task_view(self):
        parse = self.nlu("llm_first", FakeModel("modify_history")).parse("blorp zzz qwerty", self.custodians)
        self.assertEqual("modify_history", parse.intent)
        self.assertGreaterEqual(parse.confidence, 0.6)

    def test_agreeing_approve_is_not_downgraded(self):
        parse = self.nlu("llm_first", FakeModel("approve_request")).parse("approve request 1 as Meera Rao", self.custodians)
        self.assertGreaterEqual(parse.confidence, 0.6)

    def test_model_failure_falls_back_to_builtin(self):
        for failing in (FakeModel(error=urllib.error.URLError("down")), FakeModel("not_a_label")):
            parse = self.nlu("llm_first", failing).parse("who has AS-2026-0001", self.custodians)
            self.assertEqual(("get_status", "nb", True), (parse.intent, parse.source, parse.llm_attempted))

    def test_local_replies_never_wait_for_the_model(self):
        model = FakeModel("help")
        nlu = self.nlu("llm_first", model)
        for text in ("yes", "no", "Anna Rossi", "SL-10001", "the second one", "2"):
            nlu.parse(text, self.custodians)
        self.assertEqual(0, model.calls)

    def test_entities_always_come_from_the_text_not_the_model(self):
        parse = self.nlu("llm_first", FakeModel("transfer_custody")).parse(
            "hand AS-2026-0001 to Ben Okafor", self.custodians)
        self.assertEqual(("AS-2026-0001",), parse.entities.sample_ids)
        self.assertEqual("C-003", parse.entities.custodians[0].custodian_id)

    def test_only_masked_text_reaches_the_model(self):
        seen = []

        def spy(url, headers, body, timeout):
            seen.append(json.loads(body)["messages"][-1]["content"])
            return FakeModel("get_status")(url, headers, body, timeout)

        self.nlu("llm_first", spy).parse("who has AS-2026-0001 asked Anna Rossi about seal SL-10001", self.custodians)
        text = seen[0]
        for secret in ("AS-2026-0001", "Anna", "Rossi", "SL-10001"):
            self.assertNotIn(secret, text)


class LlmOnlyModeTests(unittest.TestCase):
    """llm_only: the model's label is final; the built-in classifier is only an outage backup."""

    def setUp(self):
        _, tools = helpers.make_tools()
        self.custodians = tools.custodian_directory().data["custodians"]

    def nlu(self, model):
        return NLU.from_examples(LLMFallback(settings(), transport=model), mode="llm_only")

    def test_model_label_is_final_even_against_a_confident_builtin(self):
        parse = self.nlu(FakeModel("get_history")).parse("who has AS-2026-0001", self.custodians)
        self.assertEqual(("get_history", "llm", True), (parse.intent, parse.source, parse.llm_attempted))
        self.assertGreaterEqual(parse.confidence, 0.6)

    def test_agreement_gets_no_bonus_because_the_builtin_does_not_vote(self):
        parse = self.nlu(FakeModel("get_status")).parse("who has AS-2026-0001", self.custodians)
        self.assertEqual(("get_status", "llm"), (parse.intent, parse.source))

    def test_approve_and_reject_are_always_confirmed_first(self):
        for label in ("approve_request", "reject_request"):
            parse = self.nlu(FakeModel(label)).parse("approve request 1 as Meera Rao", self.custodians)
            self.assertEqual(label, parse.intent)
            self.assertLess(parse.confidence, 0.6, label)

    def test_vague_one_word_message_is_confirmed_before_acting_on_the_models_guess(self):
        parse = self.nlu(FakeModel("get_history")).parse("custody", self.custodians)
        self.assertEqual("get_history", parse.intent)
        self.assertLess(parse.confidence, 0.6)           # the dialogue asks "do you want to ...?"
        self.assertGreaterEqual(parse.confidence, 0.35)

    def test_clear_one_word_command_is_not_slowed_down_by_the_extra_question(self):
        for word, label in (("history", "get_history"), ("pending", "list_pending")):
            parse = self.nlu(FakeModel(label)).parse(word, self.custodians)
            self.assertGreaterEqual(parse.confidence, 0.6, word)

    def test_vague_but_not_a_task_is_just_a_redirect(self):
        parse = self.nlu(FakeModel("out_of_scope")).parse("Names", self.custodians)
        self.assertGreaterEqual(parse.confidence, 0.6)

    def test_llm_only_outage_does_not_fall_back_to_the_builtin_classifier(self):
        parse = self.nlu(FakeModel(error=urllib.error.URLError("down"))).parse("who has AS-2026-0001", self.custodians)
        self.assertEqual(("unclear", "llm"), (parse.intent, parse.source))

    def test_safety_rule_and_local_replies_still_apply(self):
        model = FakeModel("get_status")
        nlu = self.nlu(model)
        self.assertEqual("rule", nlu.parse("delete the history of AS-2026-0001", self.custodians).source)
        for text in ("yes", "Anna Rossi", "the second one"):
            nlu.parse(text, self.custodians)
        self.assertEqual(0, model.calls)


class ModelAbstentionTests(unittest.TestCase):
    """The model may answer "unclear"; junk then gets a rephrase request instead of an invented intent."""

    def setUp(self):
        _, self.tools = helpers.make_tools()
        self.custodians = self.tools.custodian_directory().data["custodians"]

    def test_unclear_label_yields_no_usable_intent_in_every_model_mode(self):
        for mode in ("hybrid", "llm_first", "llm_only"):
            nlu = NLU.from_examples(LLMFallback(settings(), transport=FakeModel("unclear")), mode=mode)
            parse = nlu.parse("Group39_", self.custodians)
            self.assertLess(parse.confidence, 0.35, mode)

    def test_dialogue_asks_to_rephrase_and_keeps_an_open_question_open(self):
        from custody_assistant.dialogue import DialogueSession
        nlu = NLU.from_examples(LLMFallback(settings(), transport=FakeModel("unclear")), mode="llm_only")
        bot = DialogueSession(self.tools, nlu)
        bot.state.frame = None
        reply = bot.handle("Group39_").text
        self.assertIn("did not understand", reply)
        self.assertNotIn("[SUCCESS]", reply)

    def test_llm_only_abstention_leaves_no_classifier_intent_behind(self):
        # "cancel that" is a confident builtin "cancel"; in llm_only the classifier must not decide, even implicitly.
        nlu = NLU.from_examples(LLMFallback(settings(), transport=FakeModel("unclear")), mode="llm_only")
        parse = nlu.parse("cancel that please", self.custodians)
        self.assertEqual("unclear", parse.intent)
        self.assertLess(parse.confidence, 0.35)
        self.assertEqual("llm", parse.source)

    def test_other_model_modes_still_keep_the_classifier_view_on_abstention(self):
        for mode in ("hybrid", "llm_first"):   # there the classifier is an intended cross-check, so its guess stays
            nlu = NLU.from_examples(LLMFallback(settings(), transport=FakeModel("unclear")), mode=mode)
            parse = nlu.parse("Group39_", self.custodians)
            self.assertNotEqual("unclear", parse.intent, mode)

    def test_unclear_never_beats_a_valid_label_the_model_actually_gave(self):
        parse = NLU.from_examples(LLMFallback(settings(), transport=FakeModel("get_status")), mode="llm_only").parse(
            "who has AS-2026-0001", self.custodians)
        self.assertEqual("get_status", parse.intent)


class FailedAnswerWithModelTests(unittest.TestCase):
    def test_model_calling_a_bad_answer_off_topic_still_gets_the_question_repeated(self):
        from custody_assistant.dialogue import DialogueSession
        _, tools = helpers.make_tools()
        answers = iter(["transfer_custody", "out_of_scope", "out_of_scope"])

        def sequence(url, headers, body, timeout):
            return FakeModel(next(answers))(url, headers, body, timeout)

        nlu = NLU.from_examples(LLMFallback(settings(), transport=sequence), mode="llm_only")
        bot = DialogueSession(tools, nlu)
        bot.handle("transfer AS-2026-0001 to Ben Okafor")
        reply = bot.handle("d").text
        self.assertIn("could not find a registered custodian in 'd'", reply)
        self.assertNotIn("outside what I can help with", reply)
        # a long off-topic sentence is still just redirected
        self.assertIn("outside what I can help with", bot.handle("could you suggest a good book about pottery").text)


class ModeConfigTests(unittest.TestCase):
    def test_default_and_validation(self):
        with mock.patch.dict(os.environ, {}):
            os.environ.pop("CUSTODY_INTENT_MODE", None)
            self.assertEqual("llm_only", load_settings(env_file=Path("/nonexistent")).intent_mode)
        with mock.patch.dict(os.environ, {"CUSTODY_INTENT_MODE": "Hybrid"}):
            self.assertEqual("hybrid", load_settings(env_file=Path("/nonexistent")).intent_mode)
        with mock.patch.dict(os.environ, {"CUSTODY_INTENT_MODE": "magic"}):
            with self.assertRaises(ConfigError):
                load_settings(env_file=Path("/nonexistent"))


if __name__ == "__main__":
    unittest.main()


class BareSealWithoutATaskTests(unittest.TestCase):
    """A model may label "Seal id is SL-12345" as a lookup; the dialogue must not guess one."""

    def test_a_seal_with_no_open_task_is_explained_not_looked_up(self):
        from custody_assistant.dialogue import DialogueSession
        conn, tools = helpers.make_tools()
        nlu = NLU.from_examples(LLMFallback(settings(), transport=FakeModel("get_status")), mode="llm_only")
        session = DialogueSession(tools, nlu)
        reply = session.handle("Seal id is SL-12345")
        self.assertIn("no transfer or registration is open", reply.text)
        self.assertNotIn("Which sample ID", reply.text)
        self.assertIsNone(session.state.frame)           # nothing was started on a guess
        conn.close()
