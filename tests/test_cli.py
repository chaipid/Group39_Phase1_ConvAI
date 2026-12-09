import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import helpers  # noqa: F401
from custody_assistant import cli


def run_cli(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "custody.db"
        # These tests exercise the CLI plumbing, not intent understanding, so they must not need a running model.
        env = mock.patch.dict(os.environ, {"CUSTODY_LOG_PATH": str(Path(self.tmp.name) / "x.log"),
                                           "CUSTODY_INTENT_MODE": "builtin"})
        env.start()
        self.addCleanup(env.stop)

    def test_once_with_seed(self):
        code, out, _ = run_cli("--db", str(self.db), "--seed", "--once", "who has AS-2026-0001")
        self.assertEqual(0, code)
        self.assertIn("held by Anna Rossi", out)

    def test_state_persists_between_runs(self):
        run_cli("--db", str(self.db), "--seed", "--once", "who has AS-2026-0001")
        script = Path(self.tmp.name) / "turns.txt"
        script.write_text("# a comment\ntransfer AS-2026-0001 from Anna Rossi to Ben Okafor seal SL-10001\nyes\n")
        transcript = Path(self.tmp.name) / "out.txt"
        code, out, _ = run_cli("--db", str(self.db), "--script", str(script), "--transcript", str(transcript))
        self.assertEqual(0, code)
        self.assertIn("[SUCCESS]", transcript.read_text())
        _, out, _ = run_cli("--db", str(self.db), "--once", "who has AS-2026-0001")
        self.assertIn("held by Ben Okafor", out)

    def test_llm_only_without_a_model_warns_and_does_not_guess(self):
        with mock.patch.dict(os.environ, {"CUSTODY_INTENT_MODE": "llm_only", "CUSTODY_LLM_BASE_URL": "",
                                          "CUSTODY_LLM_MODEL": ""}):
            code, out, _ = run_cli("--db", str(self.db), "--seed", "--once", "who has AS-2026-0001")
            self.assertEqual(0, code)
            self.assertNotIn("held by", out)             # no silent hand-over to the built-in classifier
            self.assertIn("not sure what you want", out)  # asks the user instead of guessing
            code, out, _ = run_cli("--db", str(self.db), "--once", "help")
            self.assertIn("I coordinate chain of custody", out)   # the literal word "help" is always answered

    def test_missing_schema_is_a_clear_error(self):
        code, _, err = run_cli("--db", str(self.db), "--once", "hello")
        self.assertEqual(2, code)
        self.assertIn("--seed", err)

    def test_unwritable_database_path_exits_cleanly(self):
        blocker = Path(self.tmp.name) / "afile"
        blocker.write_text("x")
        code, _, err = run_cli("--db", str(blocker / "custody.db"), "--seed", "--once", "hello")
        self.assertEqual(2, code)
        self.assertIn("could not open", err)

    def test_missing_script_file(self):
        run_cli("--db", str(self.db), "--seed", "--once", "hello")
        code, _, err = run_cli("--db", str(self.db), "--script", str(Path(self.tmp.name) / "nope.txt"))
        self.assertEqual(2, code)
        self.assertIn("cannot read script file", err)

    def test_missing_training_data_is_reported_as_such_not_as_a_database_error(self):
        run_cli("--db", str(self.db), "--seed", "--once", "hello")
        with mock.patch("custody_assistant.cli.NLU.from_examples", side_effect=FileNotFoundError("intent_examples.json")):
            code, _, err = run_cli("--db", str(self.db), "--once", "hello")
        self.assertEqual(2, code)
        self.assertIn("intent training data", err)
        self.assertNotIn("custody database", err)

    def test_bad_notify_mode_is_a_configuration_error(self):
        with mock.patch.dict(os.environ, {"CUSTODY_NOTIFY_MODE": "pigeon"}):
            code, _, err = run_cli("--db", str(self.db), "--seed", "--once", "hello")
        self.assertEqual(2, code)
        self.assertIn("configuration error", err)


if __name__ == "__main__":
    unittest.main()
