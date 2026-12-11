"""Show how the language layer reads a message, without running the dialogue or touching the database.

For each message it prints what NLU.parse produced: the sanitised and masked text (what a model would see), the
intent with its confidence and who decided it (rule, classifier or model), the classifier's own top guesses, and
every entity found by the rules. Useful for demos, debugging a misread message, and explaining a decision.

Usage (from the repository root):
  python scripts/nlu_inspect.py "who has AS-2026-0001" "the seal SL-10001 is broken"
  python scripts/nlu_inspect.py --json "approve request 1 as Meera Rao"
  python scripts/nlu_inspect.py --mode llm_only "hand it to Ben"     # asks the model configured in .env
  echo "who has AS-2026-0002" | python scripts/nlu_inspect.py           # one message per input line

The default mode is builtin (offline and deterministic). The synthetic demo custodians are used for name lookup.
"""

import argparse
import dataclasses
import json
import sys
from pathlib import Path
from typing import Optional, TextIO

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from custody_assistant.config import INTENT_MODES, ConfigError, load_settings  # noqa: E402
from custody_assistant.db import DEMO_CUSTODIANS  # noqa: E402
from custody_assistant.models import Custodian  # noqa: E402
from custody_assistant.nlu import NLU, InvalidInput, Parse  # noqa: E402

TOP_GUESSES = 3


def demo_custodians() -> list[Custodian]:
    """The same synthetic people the seeded database holds, so names resolve exactly as in the chat."""
    return [Custodian(cid, name, role) for cid, name, role in DEMO_CUSTODIANS]


def make_nlu(mode: str) -> NLU:
    """builtin needs nothing else; the model modes read the CUSTODY_LLM_* settings exactly like the chat does."""
    if mode == "builtin":
        return NLU.from_examples(mode="builtin")
    from custody_assistant.cli import build_nlu   # imported here so builtin use never loads the model client
    settings = dataclasses.replace(load_settings(), intent_mode=mode)
    if not settings.llm_enabled:
        print(f"warning: mode {mode} but no model is configured (CUSTODY_LLM_*); model answers will be missing.",
              file=sys.stderr)
    return build_nlu(settings)


def summarise(parse: Parse) -> dict:
    """The parse as plain data: only the fields that explain the decision, and only entities that were found."""
    e = parse.entities
    entities = {
        "sample_ids": list(e.sample_ids), "seal_ids": list(e.seal_ids), "new_seal_ids": list(e.new_seal_ids),
        "site_codes": list(e.site_codes), "request_ids": list(e.request_ids),
        "custodians": [{"text": m.text, "id": m.custodian_id, "candidates": list(m.candidates), "role_cue": m.cue}
                       for m in e.custodians],
        "near_miss_sample_ids": [typed for typed, _ in e.near_miss_sample_ids],
        "near_miss_seal_ids": list(e.near_miss_seal_ids), "unrecognised_codes": list(e.code_like_terms),
        "seal_damaged": e.seal_damaged, "pronoun_it": e.pronoun_ref, "pronoun_person": e.person_pronoun,
        "ordinal": e.ordinal, "list_limit": list(e.list_limit) if e.list_limit else None,
    }
    return {
        "text": parse.text, "masked": parse.masked,
        "intent": parse.intent, "confidence": round(parse.confidence, 3), "decided_by": parse.source,
        "model_asked": parse.llm_attempted, "vocabulary_coverage": round(parse.coverage, 3),
        "classifier_top": [[intent, round(p, 3)] for intent, p in parse.ranked[:TOP_GUESSES]],
        "polarity": parse.polarity, "entity_only": parse.entity_only, "how_to": parse.how_to,
        "unsupported": parse.unsupported, "seal_question": parse.seal_question,
        # "is" checks, not "in": ordinal 0 ("the first one") equals False and must still be shown.
        "entities": {k: v for k, v in entities.items() if v is not None and v is not False and v != []},
    }


def render(info: dict) -> str:
    """Human-readable block for one message."""
    lines = [f"message : {info['text']}",
             f"masked  : {info['masked']}",
             f"intent  : {info['intent']}  confidence {info['confidence']}  decided by {info['decided_by']}"
             + ("  (model asked)" if info["model_asked"] else ""),
             "builtin : " + ", ".join(f"{i} {p}" for i, p in info["classifier_top"])
             + f"  (vocabulary coverage {info['vocabulary_coverage']})"]
    for key in ("polarity", "how_to", "unsupported"):
        if info[key]:
            lines.append(f"{key:8}: {info[key]}")
    for key, value in info["entities"].items():
        lines.append(f"  {key}: {json.dumps(value)}")
    return "\n".join(lines)


def main(argv: Optional[list[str]] = None, stdin: TextIO = sys.stdin, stdout: TextIO = sys.stdout) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("messages", nargs="*", help="messages to inspect (default: read one per line from stdin)")
    parser.add_argument("--mode", choices=INTENT_MODES, default="builtin", help="intent mode (default builtin)")
    parser.add_argument("--json", action="store_true", help="print one JSON object per message")
    args = parser.parse_args(argv)
    messages = args.messages or [line.rstrip("\n") for line in stdin if line.strip()]
    try:
        nlu = make_nlu(args.mode)
    except ConfigError as exc:
        print(f"configuration error: {exc}", file=sys.stderr)
        return 2
    custodians = demo_custodians()
    invalid = 0
    for i, message in enumerate(messages):
        try:
            info = summarise(nlu.parse(message, custodians))
        except InvalidInput as exc:   # the same refusal the chat gives (empty or oversized message)
            invalid += 1
            info = {"text": message[:60], "error": str(exc)}
            print(json.dumps(info) if args.json else f"message : {info['text']}\nerror   : {exc}", file=stdout)
            continue
        if args.json:
            print(json.dumps(info, ensure_ascii=False), file=stdout)
        else:
            print(("\n" if i else "") + render(info), file=stdout)
    return 1 if invalid and invalid == len(messages) else 0


if __name__ == "__main__":
    sys.exit(main())
