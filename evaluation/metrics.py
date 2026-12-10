"""Evaluation helpers shared by the unit tests and evaluation/run_evaluation.py."""

import json
from collections import Counter
from pathlib import Path
from typing import Sequence

from custody_assistant.dialogue import ACCEPT_CONFIDENCE
from custody_assistant.models import Custodian
from custody_assistant.nlu import NLU

EVAL_PATH = Path(__file__).resolve().parent / "intent_eval.json"


def load_eval_set(path: Path = EVAL_PATH) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def evaluate_intents(nlu: NLU, custodians: Sequence[Custodian], data: list[dict]) -> dict:
    """Accuracy, per-intent precision/recall/F1, and accept/abstain behaviour at the dialogue threshold."""
    tp: Counter = Counter()
    fp: Counter = Counter()
    fn: Counter = Counter()
    correct = accepted = accepted_correct = 0
    errors = []
    for item in data:
        parse = nlu.parse(item["text"], custodians)
        truth, guess = item["intent"], parse.intent
        if guess == truth:
            correct += 1
            tp[truth] += 1
        else:
            fp[guess] += 1
            fn[truth] += 1
            errors.append({"text": item["text"], "expected": truth, "predicted": guess,
                           "confidence": round(parse.confidence, 3)})
        if parse.confidence >= ACCEPT_CONFIDENCE:
            accepted += 1
            accepted_correct += guess == truth

    per_intent = {}
    for intent in sorted({d["intent"] for d in data}):
        precision = tp[intent] / (tp[intent] + fp[intent]) if tp[intent] + fp[intent] else 0.0
        recall = tp[intent] / (tp[intent] + fn[intent]) if tp[intent] + fn[intent] else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_intent[intent] = {"precision": round(precision, 3), "recall": round(recall, 3), "f1": round(f1, 3),
                              "support": tp[intent] + fn[intent]}
    total = len(data)
    return {
        "utterances": total,
        "accuracy_argmax": round(correct / total, 4),
        "macro_f1": round(sum(v["f1"] for v in per_intent.values()) / len(per_intent), 4),
        "accept_threshold": ACCEPT_CONFIDENCE,
        "accepted": accepted,
        "accepted_accuracy": round(accepted_correct / accepted, 4) if accepted else None,
        "abstained": total - accepted,
        "per_intent": per_intent,
        "errors": errors,
    }
