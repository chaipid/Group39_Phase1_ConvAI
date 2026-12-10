"""Regression tests for the bugs found in review (one test class per bug)."""

import contextlib
import io
import json
import unittest
import urllib.error
from unittest import mock

import helpers
from custody_assistant import cli
from custody_assistant.config import Settings, load_settings
from custody_assistant.dialogue import DialogueSession
from custody_assistant.llm_fallback import LLMFallback
from custody_assistant.nlu import NLU
from custody_assistant.models import SEAL_MISMATCH_LOCK_LIMIT, ToolStatus
from custody_assistant.nlu import seal_reported_damaged

TRANSFER = "transfer AS-2026-0001 from Anna Rossi to Ben Okafor seal {seal}"


def status_of(conn, sample_id="AS-2026-0001"):
    return conn.execute("SELECT status FROM samples WHERE sample_id = ?", (sample_id,)).fetchone()[0]


def holder_of(conn, sample_id="AS-2026-0001"):
    return conn.execute("SELECT current_custodian_id FROM samples WHERE sample_id = ?", (sample_id,)).fetchone()[0]


class Bug1SealGuessingLocksTheSample(unittest.TestCase):
    """Before: wrong seals only logged incidents, so SL-10002, SL-10003, ... could be tried until one passed."""

    def setUp(self):
        self.conn, self.tools = helpers.make_tools()

    def test_wrong_seals_below_the_limit_do_not_lock(self):
        for n in range(SEAL_MISMATCH_LOCK_LIMIT - 1):
            r = self.tools.transfer_custody("AS-2026-0001", "C-001", "C-003", f"SL-2000{n}")
            self.assertEqual("SEAL_MISMATCH", r.code)
            self.assertFalse(r.data["locked"])
        self.assertEqual("ACTIVE", status_of(self.conn))

    def test_reaching_the_limit_locks_and_the_right_seal_no_longer_works(self):
        for n in range(SEAL_MISMATCH_LOCK_LIMIT):
            r = self.tools.transfer_custody("AS-2026-0001", "C-001", "C-003", f"SL-2000{n}")
        self.assertTrue(r.data["locked"])
        self.assertEqual("COMPROMISED", status_of(self.conn))
        after = self.tools.transfer_custody("AS-2026-0001", "C-001", "C-003", "SL-10001")
        self.assertEqual(ToolStatus.FAILED, after.status)
        self.assertEqual("SAMPLE_LOCKED", after.code)
        self.assertEqual("C-001", holder_of(self.conn))
        kinds = [r[0] for r in self.conn.execute("SELECT kind FROM incidents")]
        self.assertIn("SAMPLE_COMPROMISED", kinds)

    def test_lock_message_is_shown_to_the_user(self):
        session, conn = helpers.make_session()
        for n in range(SEAL_MISMATCH_LOCK_LIMIT):
            session.handle(TRANSFER.format(seal=f"SL-2000{n}"))
            reply = session.handle("yes")
        self.assertIn("[FAILED]", reply.text)
        self.assertIn("locked (COMPROMISED)", reply.text)

    def test_wrong_seals_before_a_handover_do_not_count_against_the_next_one(self):
        conn, tools = helpers.make_tools()
        for n in range(SEAL_MISMATCH_LOCK_LIMIT - 1):
            tools.transfer_custody("AS-2026-0001", "C-001", "C-003", f"SL-2000{n}")
        self.assertEqual(ToolStatus.SUCCESS, tools.transfer_custody("AS-2026-0001", "C-001", "C-003", "SL-10001").status)
        after = tools.transfer_custody("AS-2026-0001", "C-003", "C-004", "SL-29999")   # the same second is enough to matter
        self.assertEqual("SEAL_MISMATCH", after.code)
        self.assertFalse(after.data["locked"])
        self.assertEqual("ACTIVE", status_of(conn))


class Bug2DamagedSealIsRefused(unittest.TestCase):
    """Before: 'the seal is broken' was ignored and the transfer was recorded as SUCCESS."""

    def test_phrases_are_detected(self):
        for text in ("seal SL-10001, the seal is broken", "the seal was tampered with", "broken seal on the box",
                     "seal looks torn"):
            self.assertTrue(seal_reported_damaged(text), text)
        for text in ("the seal is not broken", "seal SL-10001 intact", "seal hasn't been opened", "the box is broken"):
            self.assertFalse(seal_reported_damaged(text), text)

    def test_dialogue_shows_it_and_the_backend_refuses_and_locks(self):
        session, conn = helpers.make_session()
        card = session.handle(TRANSFER.format(seal="SL-10001") + ", the seal is broken")
        self.assertIn("seal reported DAMAGED", card.text)
        reply = session.handle("yes")
        self.assertIn("[FAILED]", reply.text)
        self.assertNotIn("[SUCCESS]", reply.text)
        self.assertEqual("C-001", holder_of(conn))
        self.assertEqual("COMPROMISED", status_of(conn))

    def test_intact_seal_still_transfers(self):
        session, conn = helpers.make_session()
        session.handle(TRANSFER.format(seal="SL-10001") + ", seal is not broken")
        self.assertIn("[SUCCESS]", session.handle("yes").text)
        self.assertEqual("C-003", holder_of(conn))


class Bug3UnreadableSealReplacesTheOldOne(unittest.TestCase):
    """Before: a mistyped seal in a correction was dropped and the confirmation silently reused the earlier seal."""

    def test_correction_with_unreadable_seal_asks_again(self):
        session, _conn = helpers.make_session()
        session.handle("transfer AS-2026-0001 from Anna Rossi to Bob seal SL-10001")
        reply = session.handle(TRANSFER.format(seal="SL-1000"))
        self.assertIn("could not read 'SL-1000'", reply.text)
        self.assertNotIn("Please confirm", reply.text)
        self.assertIn("Please confirm", session.handle("SL-10001").text)


class Bug4SealWithALetterIsReported(unittest.TestCase):
    """Before: 'SL-1X001' (or letter O instead of zero) was not recognised at all and silently dropped."""

    def test_letter_inside_the_seal_is_named(self):
        for typed in ("SL-1X001", "SL-1OOO1"):
            session, _conn = helpers.make_session()
            reply = session.handle(TRANSFER.format(seal=typed))
            self.assertIn(f"could not read '{typed}'", reply.text)

    def test_ordinary_words_are_not_taken_as_seals(self):
        session, _conn = helpers.make_session()
        reply = session.handle("who has AS-2026-0001, it is in a slow courier van")
        self.assertNotIn("could not read", reply.text)


class Bug6ModelServerDownIsAnnounced(unittest.TestCase):
    """Before: in llm_only with the model server down, every reply was 'not sure' and nothing said why."""

    def test_warning_when_unreachable(self):
        env = {"CUSTODY_INTENT_MODE": "llm_only", "CUSTODY_LLM_BASE_URL": "http://localhost:9/v1",
               "CUSTODY_LLM_MODEL": "m", "CUSTODY_LLM_ALLOWED_HOSTS": "localhost"}
        with mock.patch.dict("os.environ", env):
            settings = load_settings()
        err = io.StringIO()
        with mock.patch.object(cli, "model_reachable", return_value=False), contextlib.redirect_stderr(err):
            cli.warn_if_model_unreachable(settings)
        self.assertIn("not reachable", err.getvalue())
        err = io.StringIO()
        with mock.patch.object(cli, "model_reachable", return_value=True), contextlib.redirect_stderr(err):
            cli.warn_if_model_unreachable(settings)
        self.assertEqual("", err.getvalue())

    def test_a_disallowed_address_is_never_contacted(self):
        env = {"CUSTODY_INTENT_MODE": "llm_only", "CUSTODY_LLM_BASE_URL": "http://169.254.169.254/latest",
               "CUSTODY_LLM_MODEL": "m", "CUSTODY_LLM_ALLOWED_HOSTS": "localhost"}
        with mock.patch.dict("os.environ", env):
            settings = load_settings()
        err = io.StringIO()
        with mock.patch.object(cli, "model_reachable") as probe, contextlib.redirect_stderr(err):
            cli.warn_if_model_unreachable(settings)
        probe.assert_not_called()   # build_nlu reports the bad address; the probe must not send anything to it
        self.assertEqual("", err.getvalue())

    def test_the_probe_does_not_follow_redirects(self):
        redirect = urllib.error.HTTPError("http://localhost:9/v1", 302, "Found", {}, None)
        opener = mock.Mock()
        opener.open.side_effect = redirect
        with mock.patch.object(cli.urllib.request, "build_opener", return_value=opener) as build:
            self.assertTrue(cli.model_reachable("http://localhost:9/v1"))   # any HTTP answer means a server is listening
        self.assertIn(cli._NoRedirect, build.call_args.args)


class Bug9GreetingDoesNotDropTheConfirmation(unittest.TestCase):
    """Before: a greeting (or a typo the model read as one) at the confirmation threw the draft away, so a later 'yes' did nothing."""

    def test_draft_survives_a_greeting_and_yes_still_submits_it(self):
        session, conn = helpers.make_session()
        session.handle(TRANSFER.format(seal="SL-10001"))
        reply = session.handle("hello")
        self.assertIn("still waiting", reply.text)
        self.assertEqual("C-001", holder_of(conn))   # nothing was submitted by the greeting
        self.assertIn("[SUCCESS]", session.handle("yes").text)
        self.assertEqual("C-003", holder_of(conn))


class Bug10GreetingLabelAtAnOpenQuestion(unittest.TestCase):
    """Before: when the model read a misspelt name ("Anna Rosi") as a greeting, the reply was "Hello..." and the question
    that was open was never repeated."""

    def session_whose_model_answers(self, *labels):
        answers = iter(labels)

        def model(url, headers, body, timeout):
            return json.dumps({"choices": [{"message": {"content": next(answers)}}]}).encode()

        settings = Settings(db_path=":memory:", log_path="x.log", llm_base_url="https://llm.example.test/v1", llm_model="m",
                            llm_allowed_hosts=("llm.example.test",))
        nlu = NLU.from_examples(LLMFallback(settings, transport=model), mode="llm_first")
        _conn, tools = helpers.make_tools()
        return DialogueSession(tools, nlu)

    def test_a_misread_name_is_explained_and_the_question_repeated(self):
        session = self.session_whose_model_answers("transfer_custody", "greeting")
        session.handle("transfer AS-2026-0001 from Anna Rossi seal SL-10001")
        reply = session.handle("Anna Rosi")
        self.assertIn("could not find a registered custodian in 'Anna Rosi'", reply.text)
        self.assertIn("Who is receiving the sample?", reply.text)
        self.assertNotIn("Hello", reply.text)

    def test_a_real_greeting_is_still_greeted(self):
        session = self.session_whose_model_answers("transfer_custody", "greeting")
        session.handle("transfer AS-2026-0001 from Anna Rossi seal SL-10001")
        self.assertIn("Hello", session.handle("hello").text)


class Bug12BareNumberDoesNotReplaceTheOpenQuestion(unittest.TestCase):
    """Before: when the model labelled a bare "10001" (a seal typed without "SL-") as a status request, the open seal question
    was dropped and replaced by "which sample ID?", so the transfer draft was lost and "SL-10001" was then refused."""

    def session_whose_model_calls_numbers_a_status_request(self):
        def model(url, headers, body, timeout):
            text = json.loads(body)["messages"][-1]["content"]
            label = "transfer_custody" if text.lower().startswith("transfer") else ("get_status" if text.strip().isdigit() else "unclear")
            return json.dumps({"choices": [{"message": {"content": label}}]}).encode()

        settings = Settings(db_path=":memory:", log_path="x.log", llm_base_url="https://llm.example.test/v1", llm_model="m",
                            llm_allowed_hosts=("llm.example.test",))
        _conn, tools = helpers.make_tools()
        return DialogueSession(tools, NLU.from_examples(LLMFallback(settings, transport=model), mode="llm_first"))

    def test_the_seal_question_stays_open_and_the_draft_survives(self):
        session = self.session_whose_model_calls_numbers_a_status_request()
        session.handle("transfer AS-2026-0001 to Ben Okafor")
        session.handle("Anna Rossi")
        reply = session.handle("10001")
        self.assertIn("'10001' does not look like a seal ID", reply.text)
        self.assertIn("What seal ID", reply.text)
        self.assertNotIn("sample ID", reply.text)
        self.assertIn("Please confirm: transfer AS-2026-0001 from Anna Rossi (C-001) to Ben Okafor (C-003)",
                      session.handle("SL-10001").text)


class Bug11IncompleteSurnameIsNotAMatch(unittest.TestCase):
    """Before: "Anna Ros" (or "Anna Ro") was accepted as Anna Rossi because any prefix of the surname fitted."""

    def test_an_incomplete_surname_is_rejected_and_the_question_repeated(self):
        for typed in ("Anna Ros", "Anna Ro"):
            session, _conn = helpers.make_session()
            session.handle("transfer AS-2026-0001 to Ben Okafor")
            reply = session.handle(typed)
            self.assertIn(f"could not find a registered custodian in '{typed}'", reply.text)
            self.assertIn("Who is the current custodian", reply.text)
            self.assertNotIn("Noted", reply.text)

    def test_the_registered_name_and_the_id_still_work(self):
        for typed in ("Anna Rossi", "anna rossi", "C-001"):
            session, _conn = helpers.make_session()
            session.handle("transfer AS-2026-0001 to Ben Okafor")
            self.assertIn("Noted: current custodian Anna Rossi", session.handle(typed).text, typed)


class Bug7And8ClearerReplies(unittest.TestCase):
    def test_off_topic_says_what_the_assistant_does(self):
        session, _conn = helpers.make_session()
        reply = session.handle("what's the weather in Bhubaneswar?")
        self.assertIn("sample custody", reply.text)

    def test_used_replacement_seal_is_explained_without_contradiction(self):
        session, _conn = helpers.make_session()
        reply = session.handle(TRANSFER.format(seal="SL-10001") + " new seal SL-10002")
        self.assertIn("without re-sealing", reply.text)
        self.assertNotIn("Please give the seal that is on this container", reply.text)


if __name__ == "__main__":
    unittest.main()
