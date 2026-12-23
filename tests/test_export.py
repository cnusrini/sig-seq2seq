# SPDX-License-Identifier: Apache-2.0
"""Export orchestration contracts; real graph parity requires a trained model."""

import subprocess
from unittest.mock import MagicMock

import pytest

from sig_seq2seq.export import export_onnx


def test_export_validation(tmp_path):
    with pytest.raises(ValueError):
        export_onnx(tmp_path / "missing", tmp_path / "output")
    output = tmp_path / "output"
    output.mkdir()
    (output / "existing").touch()
    with pytest.raises(ValueError):
        export_onnx(tmp_path, output)


def test_export_graphs(monkeypatch, tmp_path):
    quantization = MagicMock()
    monkeypatch.setattr("sig_seq2seq.export.importlib.import_module", lambda _: quantization)
    output = tmp_path / "output"

    def export_command(args, check, env):
        assert check
        assert env["HF_HUB_OFFLINE"] == "1"
        assert env["TRANSFORMERS_OFFLINE"] == "1"
        (output / "encoder_model.onnx").touch()
        (output / "decoder_model.onnx").touch()

    monkeypatch.setattr(subprocess, "run", export_command)
    paths = export_onnx(tmp_path, output)
    assert [path.name for path in paths] == ["decoder_model.int8.onnx", "encoder_model.int8.onnx"]
    assert quantization.quantize_dynamic.call_count == 2


def test_empty_and_failed_export(monkeypatch, tmp_path):
    monkeypatch.setattr("sig_seq2seq.export.importlib.import_module", lambda _: MagicMock())
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: None)
    with pytest.raises(RuntimeError, match="no ONNX"):
        export_onnx(tmp_path, tmp_path / "empty")
