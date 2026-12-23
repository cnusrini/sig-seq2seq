# SPDX-License-Identifier: Apache-2.0
"""Experimental local ONNX export and dynamic INT8 graph quantization."""

from __future__ import annotations

import importlib
import os
import subprocess
import sys
from pathlib import Path


def export_onnx(model_path: Path, output: Path) -> list[Path]:
    """Export local encoder/decoder graphs with Optimum and quantize each graph.

    Requires the onnx and neural extras. This integration does not promise model
    parity or speed: evaluate generated graphs on a held-out corpus before use.
    """
    if not model_path.is_dir():
        raise ValueError("model_path must be a local model directory")
    if output.exists() and any(output.iterdir()):
        raise ValueError("output directory must be empty")
    quantization = importlib.import_module("onnxruntime.quantization")
    output.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "optimum.exporters.onnx",
            "--model",
            str(model_path),
            "--task",
            "text2text-generation",
            str(output),
        ],
        check=True,
        env={**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"},
    )
    graphs = sorted(output.glob("*.onnx"))
    if not graphs:
        raise RuntimeError("export produced no ONNX graphs")
    quantized = []
    for graph in graphs:
        target = graph.with_name(graph.stem + ".int8.onnx")
        quantization.quantize_dynamic(
            str(graph), str(target), weight_type=quantization.QuantType.QInt8
        )
        quantized.append(target)
    return quantized
