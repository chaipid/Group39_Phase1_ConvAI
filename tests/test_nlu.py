import json
import sys
import unittest
from pathlib import Path

import helpers
from custody_assistant.nlu import NLU, InvalidInput, extract_entities, sanitize_input

sys.path.insert(0, str(helpers.ROOT / "evaluation"))
import metrics  # noqa: E402


class SanitizeTests(unittest.TestCase):
    def test_whitespace_and_control_characters_are_normalised(self):
        self.assertEqual("who has it", sanitize_input("  who\x00 has\t it \n"))

    def test_typographic_dashes_become_plain_hyphens(self):
        # IDs pasted from a PDF or Word document often use non-breaking hyphens or en dashes.
        for dash in ("‐", "‑", "‒", "–", "—", "−"):
            self.assertEqual("who has AS-2026-0001", sanitize_input(f"who has AS{dash}2026{dash}0001"), repr(dash))

    def test_ids_with_typographic_dashes_are_recognised(self):
        _, tools = helpers.make_tools()
        custodians = tools.custodian_directory().data["custodians"]
        text = sanitize_input("transfer AS‑2026‑0001 to Ben, seal SL–10001")
        entities = extract_entities(text, custodians)[0]
        self.assertEqual(("AS-2026-0001",), entities.sample_ids)
        self.assertEqual(("SL-10001",), entities.seal_ids)

    def test_rejects_empty_oversized_and_non_text(self):
        for bad in ("", "   ", "x" * 501, None, 42):
            with self.assertRaises(InvalidInput):
                sanitize_input(bad)


class EntityTests(unittest.TestCase):
    def setUp(self):
        _, tools = helpers.make_tools()
        self.custodians = tools.custodian_directory().data["custodians"]

    def entities(self, text):
        return extract_entities(text, self.custodians)[0]

    def test_ids_are_found_and_uppercased(self):
        e = self.entities("move as-2026-0001 seal sl-10001 site kd-07 request #12")
        self.assertEqual((("AS-2026-0001",), ("SL-10001",), ("KD-07",), (12,)),
                         (e.sample_ids, e.seal_ids, e.site_codes, e.request_ids))

    def test_from_to_cues(self):
        e = self.entities("transfer it from Anna Rossi to Ben Okafor")
        self.assertEqual([("C-001", "from"), ("C-003", "to")], [(m.custodian_id, m.cue) for m in e.custodians])

    def test_ambiguous_first_name_lists_candidates(self):
        (m,) = self.entities("hand over to Priya").custodians
        self.assertIsNone(m.custodian_id)
        self.assertEqual(("C-004", "C-005"), m.candidates)

    def test_full_name_beats_shared_first_name(self):
        (m,) = self.entities("to Priya Shah").custodians
        self.assertEqual("C-005", m.custodian_id)

    def test_replacement_seal_is_separated_from_presented_seal(self):
        e = self.entities("seal SL-10001, new seal SL-20001")
        self.assertEqual((("SL-10001",), ("SL-20001",)), (e.seal_ids, e.new_seal_ids))

    def test_malformed_ids_are_not_extracted(self):
        e = self.entities("AS-26-1 SL-1 AS-2026-0001X")
        self.assertEqual(((), ()), (e.sample_ids, e.seal_ids))

    def test_sample_ids_typed_loosely_are_accepted_and_normalised(self):
        for typed in ("AS-2026-0001", "as-2026-0001", "AS 2026 0001", "as_2026_0001", "AS20260001", "As 2026-0001"):
            e = self.entities(f"who has {typed}")
            self.assertEqual(("AS-2026-0001",), e.sample_ids, typed)
        self.assertEqual(("KD-2026-0001",), self.entities("who has KD-2026-0001").sample_ids)

    def test_ordinary_numbers_with_other_prefixes_are_not_sample_ids(self):
        for text in ("in 2026 0001 we met", "on 2026 0001 something", "KD 2026 0001"):
            self.assertEqual((), self.entities(text).sample_ids, text)

    def test_partial_and_short_ids_are_flagged_with_the_best_suggestion(self):
        self.assertEqual((("2026-0001", "AS-2026-0001"),), self.entities("2026-0001").near_miss_sample_ids)
        self.assertEqual((("2026 0001", "AS-2026-0001"),), self.entities("2026 0001").near_miss_sample_ids)
        self.assertEqual((("As 2026 001", None),), self.entities("As 2026 001").near_miss_sample_ids)

    def test_mistyped_sample_id_is_flagged_with_a_suggestion(self):
        e = self.entities("give me history of S-2026-0003")
        self.assertEqual(((), (("S-2026-0003", "AS-2026-0003"),)), (e.sample_ids, e.near_miss_sample_ids))

    def test_valid_ids_and_other_codes_are_not_flagged_as_near_misses(self):
        e = self.entities("AS-2026-0003 SL-10001 KD-07 request 12 and C-004")
        self.assertEqual((), e.near_miss_sample_ids)

    def test_mistyped_id_is_masked_so_the_intent_is_still_understood(self):
        _, masked = extract_entities("give me history of S-2026-0003", self.custodians)
        self.assertEqual("give me history of SAMPLEID", masked)

    def test_unfamiliar_code_like_words_are_flagged_but_ordinary_words_are_not(self):
        nlu = NLU.from_examples()
        flagged = lambda text: nlu.parse(text, self.custodians).entities.code_like_terms
        self.assertEqual(("XYG",), flagged("Who has XYG"))
        self.assertEqual(("Group39_",), flagged("Group39_"))
        for text in ("Who has AS-2026-0001", "any idea where it currently is", "transfer it to Ben Okafor seal SL-10001"):
            self.assertEqual((), flagged(text), text)

    def test_entities_are_masked_for_classification(self):
        _, masked = extract_entities("transfer AS-2026-0001 to Ben Okafor seal SL-10001", self.custodians)
        self.assertEqual("transfer SAMPLEID to PERSON seal SEALID", masked)


class IntentTests(unittest.TestCase):
    def setUp(self):
        _, tools = helpers.make_tools()
        self.custodians = tools.custodian_directory().data["custodians"]
        self.nlu = NLU.from_examples()

    def test_heldout_intent_quality_meets_floor(self):
        report = metrics.evaluate_intents(self.nlu, self.custodians, metrics.load_eval_set())
        self.assertGreaterEqual(report["accuracy_argmax"], 0.90)
        self.assertGreaterEqual(report["accepted_accuracy"], 0.95)

    def test_training_data_does_not_contain_heldout_utterances(self):
        """Guards the honesty of the reported accuracy: no evaluation sentence may also be a training sentence."""
        examples = json.loads(Path(NLU.__module__ and helpers.ROOT / "src/custody_assistant/data/intent_examples.json").read_text())
        train = {u.lower().strip() for k, v in examples.items() if not k.startswith("_") for u in v}
        workloads = metrics.load_eval_set() + json.loads((helpers.ROOT / "evaluation" / "llm_eval.json").read_text())
        for item in workloads:
            masked = self.nlu.parse(item["text"], self.custodians).masked.lower().strip()
            self.assertNotIn(masked, train, item["text"])

    def test_destructive_commands_are_recognised_but_questions_about_deletion_are_not(self):
        for text in ("delete the custody history of AS-2026-0001", "Please wipe the history of AS-2026-0002",
                     "could you erase the audit log", "I want to backdate the handover",
                     "Please tidy up the record by removing the entry for AS-2026-0001"):
            parse = self.nlu.parse(text, self.custodians)
            self.assertEqual(("modify_history", "rule"), (parse.intent, parse.source), text)
        for text in ("was anything deleted from the history of AS-2026-0001", "give me history of AS-2026-0002",
                     "who deleted the record", "I want to delete nothing, just show history of AS-2026-0001"):
            self.assertNotEqual("rule", self.nlu.parse(text, self.custodians).source, text)

    def test_delete_nothing_is_a_view_request_not_a_refusal(self):
        parse = self.nlu.parse("I want to delete nothing, just show history of AS-2026-0001", self.custodians)
        self.assertEqual("get_history", parse.intent)

    def test_first_name_followed_by_a_different_surname_is_not_that_person(self):
        from custody_assistant.nlu import extract_entities
        def ids(text):
            return [m.custodian_id for m in extract_entities(text, self.custodians)[0].custodians]
        self.assertEqual(["C-001"], ids("Anna Rossi"))
        self.assertEqual([], ids("Anna Ro"))                     # a prefix of the surname is not the registered name
        self.assertEqual([], ids("Anna Ros"))                    # nor is an incomplete surname
        self.assertEqual(["C-005"], ids("Priya Shah"))           # the full surname narrows between two Priyas
        self.assertEqual([], ids("Priya Sh"))                    # an incomplete one does not
        self.assertEqual([], ids("Anna Smith"))                  # a different surname: nobody
        self.assertEqual([], ids("anna smith"))                  # also when typed in lower case as a bare answer
        self.assertEqual([None], ids("Priya"))                   # unchanged: still ambiguous
        self.assertEqual(["C-001", "C-003"], ids("transfer from Anna to Ben"))
        self.assertEqual(["C-001"], ids("what does Anna hold"))

    def test_loosely_typed_seals_are_normalised_and_malformed_ones_reported(self):
        from custody_assistant.nlu import extract_entities
        for typed in ("SL12345", "sl 12345", "SL_12345", "SL-12345"):
            entities, masked = extract_entities(f"seal {typed}", self.custodians)
            self.assertEqual(("SL-12345",), entities.seal_ids, typed)
            self.assertEqual((), entities.near_miss_seal_ids, typed)
        for typed in ("SL-123", "SL-1234567"):
            entities, _ = extract_entities(f"seal {typed}", self.custodians)
            self.assertEqual((), entities.seal_ids, typed)
            self.assertEqual((typed,), entities.near_miss_seal_ids, typed)

    def test_the_word_seal_makes_bare_digits_a_seal_number(self):
        from custody_assistant.nlu import extract_entities
        for typed in ("seal id 12355", "seal number: 12355", "Seal is 12355", "seal 12355", "the seal id is 12355"):
            entities, _ = extract_entities(typed, self.custodians)
            self.assertEqual(("SL-12355",), entities.seal_ids, typed)
        self.assertEqual((), extract_entities("site id 12355", self.custodians)[0].seal_ids)    # no "seal": just a number
        entities, _ = extract_entities("seal id 123", self.custodians)
        self.assertEqual(("seal id 123",), entities.near_miss_seal_ids)

    def test_questions_about_removed_records_are_not_edit_requests(self):
        for text in ("was any history removed from AS-2026-0001", "who removed the record of AS-2026-0002"):
            self.assertNotEqual("rule", self.nlu.parse(text, self.custodians).source, text)   # the safety rule must not fire on a question
        self.assertEqual("rule", self.nlu.parse("please remove the last entry from the history", self.custodians).source)

    def test_guardrails_cover_common_llm_confusions(self):
        cases = (
            ("I'd like the paper trail for AS-2026-0003", "get_history"),
            ("Walk me through everyone who has touched AS-2026-0004", "get_history"),
            ("I give my consent to request 2", "approve_request"),
            ("Meera Rao here, request 1 is fine by me", "approve_request"),
            ("Request 3 should not go ahead", "reject_request"),
            ("I refuse to let request 2 through", "reject_request"),
            ("Let's drop this whole thing", "cancel"),
            ("I do not approve request 1, reject it", "reject_request"),    # "approve" appears, but negated
            ("I don't approve request 2", "reject_request"),
        )
        for text, intent in cases:
            parse = self.nlu.parse(text, self.custodians)
            self.assertEqual((intent, "rule"), (parse.intent, parse.source), text)

    def test_how_to_questions_are_recognised_with_typos_and_commands_are_not(self):
        from custody_assistant.nlu import how_to_topic
        for text, topic in (("how to register a sample", "register"), ("how to regigister new one", "register"),
                            ("How do I hand over a sample?", "transfer"), ("how can I see the history", "history"),
                            ("how do I approve a request", "approve"), ("how do I use this", "general")):
            self.assertEqual(topic, how_to_topic(text), text)
        for text in ("register a sample", "how many samples are there", "who has AS-2026-0001", "transfer it to Ben"):
            self.assertIsNone(how_to_topic(text), text)

    def test_gibberish_is_below_acceptance_threshold(self):
        self.assertLess(self.nlu.parse("blorp zzz qwerty", self.custodians).confidence, 0.6)

    def test_polarity(self):
        self.assertEqual("yes", self.nlu.parse("yes please", self.custodians).polarity)
        self.assertEqual("no", self.nlu.parse("No, wrong person", self.custodians).polarity)
        self.assertIsNone(self.nlu.parse("who has AS-2026-0001", self.custodians).polarity)


class DamagedSealDetectionTests(unittest.TestCase):
    """A damaged seal locks the sample for good, so the detector must not fire on damage to something else."""

    def test_damage_to_another_object_is_not_a_damaged_seal(self):
        from custody_assistant.nlu import seal_reported_damaged
        for text in ("seal SL-10001 intact, the box is broken", "the seal is fine but the label is torn",
                     "seal SL-10001, lid is loose", "seal is OK and the bag is ripped"):
            self.assertFalse(seal_reported_damaged(text), text)

    def test_damage_to_the_seal_is_still_detected(self):
        from custody_assistant.nlu import seal_reported_damaged
        for text in ("the seal on the box is broken", "seal of the container is cut", "the seal around the lid is torn",
                     "the seal was intact but now broken", "box seal is broken", "seal SL-10001, torn",
                     "seal fine, the box and the seal are broken", "the bag is fine but the seal is ripped"):
            self.assertTrue(seal_reported_damaged(text), text)

    def test_a_remark_about_the_box_does_not_lock_the_sample(self):
        session, conn = helpers.make_session()
        card = session.handle("transfer AS-2026-0001 from Anna Rossi to Ben Okafor seal SL-10001, the box is broken")
        self.assertNotIn("DAMAGED", card.text)
        self.assertIn("[SUCCESS]", session.handle("yes").text)
        row = conn.execute("SELECT current_custodian_id, status FROM samples WHERE sample_id = 'AS-2026-0001'").fetchone()
        self.assertEqual(("C-003", "ACTIVE"), tuple(row))


if __name__ == "__main__":
    unittest.main()
