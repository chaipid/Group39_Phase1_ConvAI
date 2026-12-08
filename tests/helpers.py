"""Shared test fixtures: an in-memory seeded database and ready-made sessions."""

import atexit
import logging
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from custody_assistant import db  # noqa: E402
from custody_assistant.dialogue import DialogueSession  # noqa: E402
from custody_assistant.nlu import NLU  # noqa: E402
from custody_assistant.tools import CustodyTools, make_notifier  # noqa: E402

# Keep test runs from writing to the real log file or spamming stderr.
logging.getLogger("custody_assistant").addHandler(logging.NullHandler())
logging.getLogger("custody_assistant").propagate = False


_OPEN_CONNECTIONS: list[sqlite3.Connection] = []


@atexit.register
def _close_connections() -> None:
    for conn in _OPEN_CONNECTIONS:
        try:
            conn.close()
        except sqlite3.Error:
            pass  # already closed by the test that used it


def make_conn() -> sqlite3.Connection:
    conn = db.connect(":memory:")
    _OPEN_CONNECTIONS.append(conn)  # keep a reference so connections close cleanly instead of at GC
    db.init_schema(conn)
    db.seed_demo_data(conn)
    return conn


def make_tools(notify_mode: str = "simulate") -> tuple[sqlite3.Connection, CustodyTools]:
    conn = make_conn()
    return conn, CustodyTools(conn, make_notifier(notify_mode))


def make_session(notify_mode: str = "simulate") -> tuple[DialogueSession, sqlite3.Connection]:
    conn, tools = make_tools(notify_mode)
    return DialogueSession(tools, NLU.from_examples()), conn


def session_for(scenario):
    """A fresh session for a scenario, with its fault (if any) applied."""
    session, conn = make_session(scenario.notify_mode)
    if scenario.fault == "db_down":
        conn.close()  # the database disappears before the first message
    return session, conn


def replay(scenario):
    """Replay a scenario; return a list of (step, BotReply, problems) tuples."""
    session, conn = session_for(scenario)
    outcome = []
    try:
        for step in scenario.steps:
            reply = session.handle(step.user)
            problems = [f"missing {s!r}" for s in step.expect if s not in reply.text]
            problems += [f"unexpected {s!r}" for s in step.forbid if s in reply.text]
            outcome.append((step, reply, problems))
    finally:
        conn.close()
    return outcome


def run_scenario(scenario):
    """Like replay() but with the reply as plain text."""
    return [(step, reply.text, problems) for step, reply, problems in replay(scenario)]
