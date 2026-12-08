"""End-to-end conversation tests (use cases, extra scenarios, negative/edge inputs)."""

import unittest

import helpers
from scenarios import SCENARIOS


class ScenarioTests(unittest.TestCase):
    def test_all_scripted_conversations(self):
        for scenario in SCENARIOS:
            with self.subTest(scenario=scenario.sid, title=scenario.title):
                for step, reply, problems in helpers.run_scenario(scenario):
                    self.assertEqual([], problems, f"input={step.user!r}\nreply={reply}")

    def test_required_coverage(self):
        kinds = [s.kind for s in SCENARIOS]
        self.assertGreaterEqual(kinds.count("use-case"), 5)
        self.assertGreaterEqual(sum(k in ("use-case", "scenario") for k in kinds), 5)
        self.assertGreaterEqual(kinds.count("negative"), 2)


class ResilienceTests(unittest.TestCase):
    def test_help_explains_the_words_a_user_needs(self):
        session, _ = helpers.make_session()
        text = session.handle("help").text
        for word in ("yes", "no", "cancel", "never mind", "it", "quit", "one question at a time", "list samples"):
            self.assertIn(word, text)

    def test_asking_for_a_sample_id_tells_the_user_how_to_see_the_options(self):
        session, _ = helpers.make_session()
        text = session.handle("Who holds a sample").text
        self.assertIn("Which sample ID", text)
        self.assertIn("list all samples", text)
        listing = session.handle("list all samples").text
        self.assertIn("AS-2026-0001", listing)

    def test_database_down_is_reported_not_crashed(self):
        session, conn = helpers.make_session()
        conn.close()  # simulate the database going away mid-session
        reply = session.handle("who has AS-2026-0001")
        self.assertIn("[FAILED]", reply.text)
        self.assertIn("Nothing was changed", reply.text)
        self.assertNotIn("[SUCCESS]", reply.text)

    def test_injection_text_leaves_tables_intact(self):
        session, conn = helpers.make_session()
        session.handle("who has AS-2026-0001'; DROP TABLE samples;--")
        count = conn.execute("SELECT COUNT(*) FROM samples").fetchone()[0]
        self.assertEqual(4, count)

    def test_failed_transfer_never_reports_success_and_leaves_state(self):
        session, conn = helpers.make_session()
        session.handle("transfer AS-2026-0002 from Ravi Menon to Ben Okafor seal SL-00000")
        reply = session.handle("yes")
        self.assertNotIn("[SUCCESS]", reply.text)
        holder = conn.execute("SELECT current_custodian_id FROM samples WHERE sample_id='AS-2026-0002'").fetchone()[0]
        self.assertEqual("C-002", holder)
        incidents = conn.execute("SELECT kind FROM incidents").fetchall()
        self.assertEqual(["SEAL_MISMATCH"], [r[0] for r in incidents])

    def test_switching_task_midway_drops_old_draft(self):
        session, _ = helpers.make_session()
        session.handle("transfer AS-2026-0001 to Ben Okafor")
        reply = session.handle("who has AS-2026-0002")
        self.assertIn("held by Ravi Menon", reply.text)
        self.assertIn("Dropped the unfinished request", reply.text)

    def test_different_sample_does_not_inherit_old_slots(self):
        session, _ = helpers.make_session()
        session.handle("transfer AS-2026-0001 from Anna Rossi to Ben Okafor")
        reply = session.handle("transfer AS-2026-0002 to Ben Okafor")
        self.assertIn("Who is the current custodian", reply.text)  # Anna from the previous draft was discarded


if __name__ == "__main__":
    unittest.main()
