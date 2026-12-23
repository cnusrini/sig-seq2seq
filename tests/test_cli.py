# SPDX-License-Identifier: Apache-2.0
"""CLI output, exit status, and experimental adapter dispatch."""

import json
from unittest.mock import MagicMock

from typer.testing import CliRunner

from sig_seq2seq.cli import app

runner = CliRunner()


def test_parse_and_errors():
    result = runner.invoke(app, ["parse", "1-2 gtts ou qid prn itch"])
    assert result.exit_code == 0
    assert json.loads(result.stdout)["dose_max"] == 2
    result = runner.invoke(app, ["parse", "1mg po bid", "--fhir"])
    assert json.loads(result.stdout)[0]["timing"]["repeat"]["frequency"] == 2
    result = runner.invoke(app, ["parse", "as directed"])
    assert result.exit_code == 2
    assert "Unsupported" in result.output
    assert runner.invoke(app, ["--help"]).exit_code == 0


def test_batch(tmp_path):
    path = tmp_path / "sigs.txt"
    path.write_text("1mg po qd\n2mg po bid\n", encoding="utf-8")
    result = runner.invoke(app, ["batch", str(path)])
    assert result.exit_code == 0
    assert len(result.stdout.splitlines()) == 2
    path.write_text("bad input\n1mg po qd\n", encoding="utf-8")
    result = runner.invoke(app, ["batch", str(path)])
    assert result.exit_code == 1
    assert json.loads(result.stdout.splitlines()[0])["line"] == 1
    assert json.loads(result.stdout.splitlines()[1])["dose_min"] == 1
    assert runner.invoke(app, ["batch", str(tmp_path / "missing")]).exit_code == 2


def test_bench():
    result = runner.invoke(app, ["bench", "--count", "10"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["count"] == 10
    assert runner.invoke(app, ["bench", "--count", "0"]).exit_code == 2


def test_train_and_export_dispatch(monkeypatch, tmp_path):
    data = tmp_path / "pairs.jsonl"
    data.write_text(json.dumps({"text": "1mg po qd", "instruction": {}}) + "\n")
    train = MagicMock()
    export = MagicMock(return_value=[tmp_path / "encoder.int8.onnx"])
    monkeypatch.setattr("sig_seq2seq.cli.train", train)
    monkeypatch.setattr("sig_seq2seq.cli.export_onnx", export)
    result = runner.invoke(
        app,
        [
            "train",
            str(tmp_path),
            str(data),
            str(tmp_path / "out"),
            "--seed",
            "7",
            "--accumulation",
            "2",
        ],
    )
    assert result.exit_code == 0, result.output
    assert train.call_args.kwargs["seed"] == 7
    assert train.call_args.kwargs["gradient_accumulation_steps"] == 2
    result = runner.invoke(app, ["export-onnx", str(tmp_path), str(tmp_path / "onnx")])
    assert result.exit_code == 0
    assert json.loads(result.stdout) == [str(tmp_path / "encoder.int8.onnx")]
