# SPDX-License-Identifier: Apache-2.0
"""Run a reproducible template regression comparison, without network access."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import statistics
from collections.abc import Callable
from pathlib import Path
from time import perf_counter
from typing import Any

from baselines import RegexBaseline, SavedPredictions
from pydantic import ValidationError

from sig_seq2seq import SigInstruction, SigParser
from sig_seq2seq.exceptions import ParsingError
from sig_seq2seq.model import LocalByT5


def fields(item: SigInstruction) -> set[tuple[int, str, str]]:
    """Nonempty clinical field values indexed by phase, excluding source and flags."""
    return {
        (index, key, json.dumps(value, sort_keys=True))
        for index, phase in enumerate(item.phases())
        for key, value in phase.model_dump(mode="json").items()
        if value is not None and value != [] and value is not False
    }


def evaluate(
    predict: Callable[[str], SigInstruction], rows: list[dict[str, Any]], *, timed: bool = True
) -> dict[str, Any]:
    """Exact phase match and micro field F1, including parser failures as misses."""
    if not rows:
        raise ValueError("evaluation corpus cannot be empty")
    hits = errors = tp = fp = fn = 0
    durations: list[float] = []
    for row in rows:
        expected = SigInstruction.model_validate(row["instruction"])
        start = perf_counter()
        try:
            actual = predict(row["text"])
        except (ParsingError, ValidationError):
            actual = None
            errors += 1
        durations.append((perf_counter() - start) * 1000)
        gold_fields = fields(expected)
        predicted = fields(actual) if actual is not None else set()
        hits += int(actual is not None and actual.phases() == expected.phases())
        tp += len(gold_fields & predicted)
        fp += len(predicted - gold_fields)
        fn += len(gold_fields - predicted)
    ordered = sorted(durations)
    return {
        "count": len(rows),
        "exact_match": hits / len(rows),
        "field_f1": 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 1.0,
        "errors": errors,
        "median_ms": statistics.median(durations) if timed else None,
        "p95_ms": ordered[max(0, int(len(ordered) * 0.95 + 0.999) - 1)] if timed else None,
        "instructions_per_second": len(rows) / (sum(durations) / 1000) if timed else None,
    }


def main() -> None:
    """Record environment and corpus digest with each measured run."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--corpus", type=Path, default=Path(__file__).with_name("sig_bench_500.jsonl")
    )
    parser.add_argument(
        "--output", type=Path, default=Path(__file__).with_name("results_sample.json")
    )
    parser.add_argument("--model", type=Path, help="optional local fine-tuned seq2seq weights")
    parser.add_argument("--predictions", type=Path, help="saved LLM JSONL outputs; accuracy only")
    args = parser.parse_args()
    raw = args.corpus.read_bytes()
    rows = [json.loads(line) for line in raw.decode("utf-8").splitlines()]
    # Warm imports and grammar outside the timed region.
    SigParser().parse("1mg po qd")
    results = {
        "rules": evaluate(SigParser().parse, rows),
        "regex_baseline": evaluate(RegexBaseline().parse, rows),
    }
    if args.model:
        results["local_seq2seq"] = evaluate(SigParser(LocalByT5(args.model)).parse, rows)
    if args.predictions:
        results["saved_model_outputs"] = evaluate(
            SavedPredictions(args.predictions).parse, rows, timed=False
        )
    report = {
        "scope": "synthetic template regression; not clinical accuracy",
        "python": platform.python_version(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "corpus_sha256": hashlib.sha256(raw).hexdigest(),
        "timing": (
            "single process, sequential batch; includes parsing and schema validation; "
            "no model load"
        ),
        "results": results,
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
