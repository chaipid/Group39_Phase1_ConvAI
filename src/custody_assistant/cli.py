"""Command-line interface: interactive chat, single message, or scripted replay."""

import argparse
import dataclasses
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Optional, TextIO

from . import db
from .config import ConfigError, Settings, load_settings
from .dialogue import DialogueSession
from .llm_fallback import LLMFallback, _NoRedirect, validate_endpoint
from .logging_setup import configure_logging, get_logger
from .nlu import NLU
from .tools import CustodyTools, make_notifier

BANNER = (
    "Archaeological sample chain-of-custody assistant (Group 39, Phase I)\n"
    "Demo data is synthetic. Receiver notifications are SIMULATED. Type 'help' for examples, 'quit' to exit."
)
# Handled here, before the language layer, so leaving the program never depends on a model call or an intent label.
_QUIT_WORDS = {"quit", "exit"}


def build_nlu(settings: Settings) -> NLU:
    """Create the NLU, attaching the configured language model for llm_only."""
    llm: Optional[LLMFallback] = None
    if settings.llm_enabled:
        try:
            llm = LLMFallback(settings)
        except ConfigError as exc:   # a disallowed or malformed model address: warn and carry on without a model, never crash
            print(f"warning: LLM fallback disabled: {exc}", file=sys.stderr)
    try:
        return NLU.from_examples(llm, mode=settings.intent_mode)
    except (OSError, ValueError) as exc:  # missing or malformed training data is not a database problem
        raise ConfigError(f"cannot load the intent training data ({type(exc).__name__}: {exc})") from exc


def model_reachable(base_url: str, timeout: float = 2.0) -> bool:
    """One quick request to an already validated model address. Any HTTP answer (even 404) means a server is listening.

    Redirects are refused, like in the model client, so the probe cannot be bounced to a host outside the allowlist.
    """
    try:
        with urllib.request.build_opener(_NoRedirect).open(base_url, timeout=timeout):  # noqa: S310 - validated by the caller
            return True
    except urllib.error.HTTPError as exc:
        exc.close()
        return True
    except (urllib.error.URLError, OSError, ValueError) as exc:
        # Only the host is logged: the base URL may carry credentials.
        get_logger().warning("model server probe failed", extra={
            "code": "MODEL_PROBE_FAILED", "host": urllib.parse.urlparse(base_url).hostname, "error": type(exc).__name__})
        return False


def warn_if_model_unreachable(settings: Settings) -> None:
    """In llm_only / llm_first the model reads every message; if its server is down, say so once at start-up instead of
    letting every reply turn into "I am not sure what you want to do"."""
    if settings.intent_mode not in ("llm_only", "llm_first") or not settings.llm_enabled:
        return
    try:
        validate_endpoint(settings.llm_base_url, settings.llm_allowed_hosts)
    except ConfigError:
        return   # a disallowed address is reported by build_nlu; it must never be contacted, not even to test it
    if not model_reachable(settings.llm_base_url):
        print(f"warning: the language model server at {settings.llm_base_url} is not reachable, so messages will not be "
              "understood in this mode. Start the model server (for example 'ollama serve') or run with "
              "CUSTODY_INTENT_MODE=builtin.", file=sys.stderr)


def build_session(settings: Settings, conn: sqlite3.Connection) -> DialogueSession:
    """Wire the layers together: database tools (with the chosen notifier) and the language layer feed one dialogue session."""
    tools = CustodyTools(conn, make_notifier(settings.notify_mode))
    return DialogueSession(tools, build_nlu(settings))


def _format_exchange(user_text: str, bot_text: str) -> str:
    """One "you>/bot>" pair in the same shape as the live chat, so transcripts match what a user saw."""
    indented = bot_text.replace("\n", "\n     ")
    return f"you> {user_text}\nbot> {indented}"


def run_script(session: DialogueSession, lines: list[str], transcript: Optional[TextIO]) -> None:
    """Replay a file of messages through one session (used to produce repeatable demo and evidence transcripts)."""
    for line in lines:
        text = line.strip()
        if not text or text.startswith("#"):   # blank lines and "#" comment lines let a demo script be annotated
            continue
        exchange = _format_exchange(text, session.handle(text).text)
        print(exchange)
        if transcript:
            transcript.write(exchange + "\n")


def run_interactive(session: DialogueSession) -> None:
    """The normal chat loop: one message in, one reply out, until quit or end of input."""
    print(BANNER)
    print(f"Intent understanding mode: {session.intent_mode}"
          + (" (built-in classifier only)" if session.intent_mode == "builtin" else ""))
    if session.intent_mode == "llm_only" and not session.has_model:
        print("WARNING: no language model is configured, so free-text messages will ask you to rephrase. "
              "Set CUSTODY_LLM_* (see README, 'Optional: a local model') or run with CUSTODY_INTENT_MODE=builtin.")
    while True:
        try:
            text = input("you> ")
        except (EOFError, KeyboardInterrupt):   # Ctrl-D / Ctrl-C end the chat cleanly instead of printing a traceback
            print()
            return
        if text.strip().lower() in _QUIT_WORDS:
            print("bot> Goodbye.")
            return
        if not text.strip():
            continue
        print("bot> " + session.handle(text).text.replace("\n", "\n     "))


def parse_args(argv: Optional[list[str]]) -> argparse.Namespace:
    # argv is a parameter (not read from sys.argv directly) so tests can call main() with their own arguments.
    p = argparse.ArgumentParser(prog="custody_assistant", description=__doc__)
    p.add_argument("--db", type=Path, help="SQLite file (default: data/custody.db or CUSTODY_DB_PATH)")
    p.add_argument("--init-db", action="store_true", help="create the schema if missing")
    p.add_argument("--seed", action="store_true", help="load the synthetic demo data (implies --init-db)")
    group = p.add_mutually_exclusive_group()   # --once and --script are alternative ways to run, never both
    group.add_argument("--once", metavar="TEXT", help="send one message and print the reply")
    group.add_argument("--script", type=Path, metavar="FILE", help="replay one user message per line")
    p.add_argument("--transcript", type=Path, help="with --script, also write the transcript to this file")
    return p.parse_args(argv)


def _open_session(args: argparse.Namespace) -> tuple[sqlite3.Connection, DialogueSession]:
    """Connect (and optionally initialise) the database; close the connection if setup fails."""
    settings = load_settings()
    if args.db:   # a --db on the command line wins over the environment, so a demo can use its own file
        settings = dataclasses.replace(settings, db_path=args.db)
    configure_logging(settings.log_path)
    conn = db.connect(settings.db_path)
    try:
        if args.init_db or args.seed:
            db.init_schema(conn)
        if args.seed:
            db.seed_demo_data(conn)
        if not db.is_initialised(conn):
            raise MissingSchema
        warn_if_model_unreachable(settings)
        return conn, build_session(settings, conn)
    except BaseException:   # BaseException on purpose: close the connection even on Ctrl-C during start-up, then re-raise
        conn.close()
        raise


class MissingSchema(Exception):
    """The database file exists but has not been initialised."""


def _run(args: argparse.Namespace, session: DialogueSession) -> int:
    """Run in the chosen mode and return the process exit code (0 success, 2 a problem the user can fix)."""
    if args.once is not None:
        print(session.handle(args.once).text)
        return 0
    if args.script is None:
        run_interactive(session)
        return 0
    try:
        lines = args.script.read_text(encoding="utf-8").splitlines()
        transcript = args.transcript.open("w", encoding="utf-8") if args.transcript else None
    except OSError as exc:
        print(f"cannot read script file or write transcript ({exc.strerror}): {args.script}", file=sys.stderr)
        return 2
    try:
        run_script(session, lines, transcript)
    finally:
        if transcript:
            transcript.close()
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    """Entry point. Every start-up problem becomes one readable message and exit code 2, never a traceback."""
    args = parse_args(argv)
    try:
        conn, session = _open_session(args)
    except ConfigError as exc:
        print(f"configuration error: {exc}", file=sys.stderr)
        return 2
    except MissingSchema:
        print("the custody database has no tables yet; run once with --seed to create it with demo data.",
              file=sys.stderr)
        return 2
    except (sqlite3.Error, OSError) as exc:
        get_logger().exception("startup failed", extra={"code": "STARTUP_FAILED"})
        print(f"could not open the custody database at the configured path: {type(exc).__name__}. "
              "Run with --seed to create it.", file=sys.stderr)
        return 2
    try:
        return _run(args, session)
    finally:
        conn.close()
