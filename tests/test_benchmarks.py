# SPDX-License-Identifier: Apache-2.0
"""Ensure comparison metrics include failures and wrong field values."""

import importlib
import json
from pathlib import Path

import pytest

from sig_seq2seq import SigInstruction, SigParser
from sig_seq2seq.exceptions import ParsingError


@pytest.fixture
def harness(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "benchmarks"))
    return importlib.import_module("bench_sig_parsers")


def test_metrics_and_failures(harness):
    item = SigInstruction(dose_min=1, dose_max=1, dose_unit="mg")
    rows = [{"text": "1 mg", "instruction": item.model_dump(mode="json")}]
    assert harness.evaluate(SigParser().parse, rows)["exact_match"] == 1
    wrong = SigInstruction(dose_min=2, dose_max=2, dose_unit="mg")
    metrics = harness.evaluate(lambda _: wrong, rows)
    assert metrics["exact_match"] == 0
    assert metrics["field_f1"] == pytest.approx(1 / 3)

    def fail(_):
        raise ParsingError("unsupported")

    metrics = harness.evaluate(fail, rows)
    assert metrics["errors"] == 1
    assert metrics["field_f1"] == 0
    with pytest.raises(ValueError):
        harness.evaluate(SigParser().parse, [])


def test_saved_predictions(harness, tmp_path):
    path = tmp_path / "predictions.jsonl"
    path.write_text(
        json.dumps(
            {"text": "1 mg", "instruction": {"dose_min": 1, "dose_max": 1, "dose_unit": "mg"}}
        )
        + "\n"
    )
    saved = harness.SavedPredictions(path)
    metrics = harness.evaluate(
        saved.parse,
        [
            {
                "text": "1 mg",
                "instruction": SigInstruction(dose_min=1, dose_max=1, dose_unit="mg").model_dump(
                    mode="json"
                ),
            }
        ],
        timed=False,
    )
    assert metrics["exact_match"] == 1
    assert metrics["median_ms"] is None
    with pytest.raises(ParsingError):
        saved.parse("missing")
    path.write_text(
        "\n".join(
            [
                json.dumps({"text": "x", "instruction": {}}),
                json.dumps({"text": "x", "instruction": {"route": "oral"}}),
            ]
        )
    )
    with pytest.raises(ValueError):
        harness.SavedPredictions(path)
