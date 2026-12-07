import pathlib
import sys
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

# Self-contained on purpose: this test must run as soon as its own module is committed, without tests/helpers.py
# (which imports the whole stack).
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from custody_assistant.config import ConfigError, load_env_file, load_settings  # noqa: E402


class ConfigTests(unittest.TestCase):
    def test_invalid_notify_mode_is_rejected(self):
        with mock.patch.dict(os.environ, {"CUSTODY_NOTIFY_MODE": "carrier-pigeon"}):
            with self.assertRaises(ConfigError):
                load_settings(env_file=Path("/nonexistent"))

    def test_llm_timeout_default_and_validation(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("CUSTODY_LLM_TIMEOUT_SECONDS", None)
            self.assertEqual(8.0, load_settings(env_file=Path("/nonexistent")).llm_timeout_seconds)
        with mock.patch.dict(os.environ, {"CUSTODY_LLM_TIMEOUT_SECONDS": "120"}):
            self.assertEqual(120.0, load_settings(env_file=Path("/nonexistent")).llm_timeout_seconds)
        for bad in ("abc", "0", "-5", "100000"):
            with mock.patch.dict(os.environ, {"CUSTODY_LLM_TIMEOUT_SECONDS": bad}):
                with self.assertRaises(ConfigError, msg=bad):
                    load_settings(env_file=Path("/nonexistent"))

    def test_env_file_does_not_override_real_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".env"
            path.write_text("# comment\nCUSTODY_TEST_A=from_file\nCUSTODY_TEST_B='quoted'\n")
            with mock.patch.dict(os.environ, {"CUSTODY_TEST_A": "from_env"}):
                load_env_file(path)
                self.assertEqual("from_env", os.environ["CUSTODY_TEST_A"])
                self.assertEqual("quoted", os.environ["CUSTODY_TEST_B"])
            os.environ.pop("CUSTODY_TEST_B", None)

    def test_malformed_env_line_names_the_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".env"
            path.write_text("OK=1\nbroken line\n")
            with self.assertRaisesRegex(ConfigError, "line 2"):
                load_env_file(path)
            os.environ.pop("OK", None)


if __name__ == "__main__":
    unittest.main()
