# SPDX-License-Identifier: Apache-2.0
"""A deliberately small regex comparator and saved-output model comparator."""

from __future__ import annotations

import json
import re
from pathlib import Path

from sig_seq2seq.exceptions import ParsingError
from sig_seq2seq.schema import SigInstruction


class RegexBaseline:
    """Recognize only explicit integer tablet instructions with daily shorthand."""

    def parse(self, text: str) -> SigInstruction:
        match = re.fullmatch(r"(?:Take )?(\d+) tabs po (qd|bid|tid|qid) x (\d+)d", text)
        if match is None:
            raise ParsingError("outside regex baseline grammar")
        dose, frequency, duration = match.groups()
        return SigInstruction(
            dose_min=float(dose),
            dose_max=float(dose),
            dose_unit="{tbl}",
            route="oral",
            frequency_value={"qd": 1, "bid": 2, "tid": 3, "qid": 4}[frequency],
            frequency_period="1 d",
            duration_days=float(duration),
        )


class SavedPredictions:
    """Read JSONL {text, instruction} predictions from an external LLM run.

    Report inference hardware, model revision, prompt, and generation settings
    alongside these predictions. Loading saved outputs does not measure inference.
    Duplicate texts must have identical predictions to be unambiguous.
    """

    def __init__(self, path: Path) -> None:
        self.predictions: dict[str, str] = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            serialized = json.dumps(row["instruction"], sort_keys=True)
            if row["text"] in self.predictions and self.predictions[row["text"]] != serialized:
                raise ValueError("conflicting predictions for duplicate text")
            self.predictions[row["text"]] = serialized

    def parse(self, text: str) -> SigInstruction:
        if text not in self.predictions:
            raise ParsingError("no saved prediction for input")
        return SigInstruction.model_validate_json(self.predictions[text])
