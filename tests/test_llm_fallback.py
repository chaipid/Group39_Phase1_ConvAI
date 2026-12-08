import json
import unittest
import urllib.error

import helpers  # noqa: F401
from custody_assistant.config import ConfigError, Settings
from custody_assistant.llm_fallback import LLMFallback, validate_endpoint
from custody_assistant.nlu import NLU

INTENTS = ("get_status", "help")


def settings(url="https://llm.example.test/v1", hosts=("llm.example.test",), key="sekret-token"):
    return Settings(db_path=":memory:", log_path="x.log", llm_base_url=url, llm_model="m",
                    llm_allowed_hosts=hosts, llm_api_key=key)


def reply_with(content):
    return lambda url, headers, body, timeout: json.dumps({"choices": [{"message": {"content": content}}]}).encode()


class EndpointValidationTests(unittest.TestCase):
    def test_allowlisted_https_host_is_accepted(self):
        self.assertEqual("https://llm.example.test/v1/chat/completions",
                         validate_endpoint("https://llm.example.test/v1", ("llm.example.test",)))

    def test_rejected_endpoints(self):
        for url, hosts in (("https://evil.test/v1", ("llm.example.test",)),      # not allowlisted
                           ("http://llm.example.test/v1", ("llm.example.test",)),  # plain http, non-loopback
                           ("ftp://llm.example.test", ("llm.example.test",)),
                           ("not a url", ("llm.example.test",)),
                           ("https://llm.example.test/v1", ())):                  # empty allowlist
            with self.assertRaises(ConfigError, msg=url):
                validate_endpoint(url, hosts)

    def test_loopback_http_is_allowed_when_listed(self):
        validate_endpoint("http://localhost:11434/v1", ("localhost",))


class ClassifyTests(unittest.TestCase):
    def test_valid_label_is_returned(self):
        llm = LLMFallback(settings(), transport=reply_with("  Get_Status.\n"))
        self.assertEqual("get_status", llm.classify("who has SAMPLEID", INTENTS))

    def test_model_may_abstain_with_unclear(self):
        self.assertEqual("unclear", LLMFallback(settings(), transport=reply_with("unclear")).classify("x", INTENTS))

    def test_off_list_and_malformed_answers_are_discarded(self):
        for transport in (reply_with("delete_everything"), lambda *a: b"not json", lambda *a: b'{"choices": []}'):
            self.assertIsNone(LLMFallback(settings(), transport=transport).classify("x", INTENTS))

    def test_network_errors_degrade_to_none(self):
        def boom(*args):
            raise urllib.error.URLError("down")
        self.assertIsNone(LLMFallback(settings(), transport=boom).classify("x", INTENTS))

    def test_only_masked_text_and_bearer_key_are_sent(self):
        seen = {}

        def capture(url, headers, body, timeout):
            seen.update(url=url, headers=headers, body=body)
            return reply_with("help")(url, headers, body, timeout)

        LLMFallback(settings(), transport=capture).classify("PERSON has SAMPLEID", INTENTS)
        self.assertEqual("Bearer sekret-token", seen["headers"]["Authorization"])
        self.assertIn(b"PERSON has SAMPLEID", seen["body"])

    def test_settings_repr_hides_the_api_key(self):
        self.assertNotIn("sekret-token", repr(settings()))


class PromptTests(unittest.TestCase):
    def test_every_known_label_is_explained_and_viewing_is_distinguished_from_editing(self):
        from custody_assistant.llm_fallback import INTENT_GUIDE, build_system_prompt
        labels = list(INTENT_GUIDE)
        prompt = build_system_prompt(labels)
        for label in labels:
            self.assertIn(f"- {label}:", prompt)
        self.assertIn("viewing only", prompt)
        self.assertIn("never for merely viewing", prompt)
        self.assertIn("exactly one label", prompt)

    def test_the_prompt_actually_sent_contains_the_guide(self):
        sent = []

        def spy(url, headers, body, timeout):
            sent.append(json.loads(body)["messages"][0]["content"])
            return reply_with("help")(url, headers, body, timeout)

        LLMFallback(settings(), transport=spy).classify("x", ("get_history", "modify_history"))
        self.assertIn("- modify_history:", sent[0])
        self.assertNotIn("- greeting:", sent[0])  # only the labels offered for this call


class NluIntegrationTests(unittest.TestCase):
    def test_llm_only_consulted_when_classifier_is_unsure(self):
        calls = []

        def counting(url, headers, body, timeout):
            calls.append(1)
            return reply_with("help")(url, headers, body, timeout)

        _, tools = helpers.make_tools()
        custodians = tools.custodian_directory().data["custodians"]
        nlu = NLU.from_examples(LLMFallback(settings(), transport=counting))
        confident = nlu.parse("who has AS-2026-0001", custodians)
        self.assertEqual(("get_status", "nb", 0), (confident.intent, confident.source, len(calls)))
        unsure = nlu.parse("blorp zzz qwerty", custodians)
        self.assertEqual(("help", "llm", 1), (unsure.intent, unsure.source, len(calls)))

    def test_entity_only_replies_never_call_the_llm(self):
        calls = []
        _, tools = helpers.make_tools()
        custodians = tools.custodian_directory().data["custodians"]
        nlu = NLU.from_examples(LLMFallback(settings(), transport=lambda *a: calls.append(1) or b""))
        nlu.parse("Anna Rossi", custodians)
        self.assertEqual([], calls)


if __name__ == "__main__":
    unittest.main()
