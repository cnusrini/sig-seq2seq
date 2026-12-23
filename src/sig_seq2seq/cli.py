# SPDX-License-Identifier: Apache-2.0
"""CLI for offline parsing, JSONL batches, local training and optional export."""

from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter
from typing import Annotated

import typer

from sig_seq2seq.exceptions import SigError
from sig_seq2seq.export import export_onnx
from sig_seq2seq.fhir_export import to_fhir
from sig_seq2seq.model import SigParser, train
from sig_seq2seq.synthetic import generate_pairs

app = typer.Typer(no_args_is_help=True)


@app.command()
def parse(text: str, fhir: bool = False) -> None:
    """Parse one supported instruction; optionally emit FHIR R4 Dosage JSON."""
    try:
        instruction = SigParser().parse(text)
    except SigError as exc:
        raise typer.BadParameter(str(exc)) from exc
    typer.echo(
        json.dumps(
            to_fhir(instruction) if fhir else instruction.model_dump(mode="json"),
            ensure_ascii=False,
        )
    )


@app.command()
def batch(path: Annotated[Path, typer.Argument(exists=True, dir_okay=False)]) -> None:
    """Parse UTF-8 lines, emitting one JSON result or error per line; exit 1 on errors."""
    failed = False
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        try:
            result = SigParser().parse(line)
            typer.echo(result.model_dump_json())
        except SigError as exc:
            failed = True
            typer.echo(json.dumps({"line": line_number, "error": str(exc)}))
    if failed:
        raise typer.Exit(1)


@app.command("train")
def train_command(
    model: Path, data: Path, output: Path, seed: int = 42, epochs: float = 1, accumulation: int = 1
) -> None:
    """Fine-tune local weights from JSONL rows containing text and instruction."""
    rows = [json.loads(line) for line in data.read_text(encoding="utf-8").splitlines()]
    pairs = [(row["text"], json.dumps(row["instruction"])) for row in rows]
    train(model, pairs, output, seed=seed, epochs=epochs, gradient_accumulation_steps=accumulation)


@app.command("export-onnx")
def export_command(model: Path, output: Path) -> None:
    """Export and dynamically quantize local seq2seq weights (experimental)."""
    typer.echo(json.dumps([str(path) for path in export_onnx(model, output)]))


@app.command()
def bench(count: Annotated[int, typer.Option(min=1)] = 500) -> None:
    """Measure the rule parser on synthetic templates; not a clinical benchmark."""
    pairs = generate_pairs(count)
    parser = SigParser()
    start = perf_counter()
    parser.parse_batch([text for text, _ in pairs])
    elapsed = perf_counter() - start
    typer.echo(
        json.dumps(
            {
                "backend": "rules",
                "count": count,
                "seconds": elapsed,
                "instructions_per_second": count / elapsed,
            }
        )
    )
