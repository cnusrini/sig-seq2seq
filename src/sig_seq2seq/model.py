# SPDX-License-Identifier: Apache-2.0
"""Conservative offline grammar and explicit, opt-in local seq2seq backend."""

from __future__ import annotations

import importlib
import re
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from sig_seq2seq.exceptions import ParsingError
from sig_seq2seq.schema import SigInstruction, TaperPhase
from sig_seq2seq.ucum_validator import DoseLimit, validate_instruction

_NUMBERS = {"i": "1", "ii": "2", "iii": "3", "one": "1", "two": "2", "three": "3", "half": "0.5"}
_UNITS = {
    "tab": "{tbl}",
    "tabs": "{tbl}",
    "tablet": "{tbl}",
    "tablets": "{tbl}",
    "cap": "{cap}",
    "caps": "{cap}",
    "capsule": "{cap}",
    "capsules": "{cap}",
    "mg": "mg",
    "ug": "ug",
    "mcg": "ug",
    "g": "g",
    "ml": "mL",
    "gtt": "{drop}",
    "gtts": "{drop}",
    "drop": "{drop}",
    "drops": "{drop}",
    "puff": "{puff}",
    "puffs": "{puff}",
}
_ROUTES = {
    "po": "oral",
    "oral": "oral",
    "top": "topical",
    "topical": "topical",
    "sc": "subcutaneous",
    "subcutaneous": "subcutaneous",
    "inhalation": "inhalation",
    "ou": "ophthalmic",
    "od": "ophthalmic",
    "os": "ophthalmic",
    "otic": "otic",
}
_FREQ = {
    "qd": (1, "1 d"),
    "daily": (1, "1 d"),
    "once daily": (1, "1 d"),
    "bid": (2, "1 d"),
    "twice daily": (2, "1 d"),
    "tid": (3, "1 d"),
    "qid": (4, "1 d"),
    "qod": (1, "2 d"),
    "qhs": (1, "1 d"),
    "weekends only": (1, "1 d"),
}
_PATTERN = re.compile(
    r"(?:(?:take|apply|instill|inhale|inject) )?"
    r"(?:(?P<low>\d+(?:\.\d+)?)(?:-(?P<high>\d+(?:\.\d+)?))? ?(?P<unit>"
    + "|".join(sorted(_UNITS, key=len, reverse=True))
    + r")\b ?|(?P<film>thin (?:layer|film)) ?)?"
    r"(?:(?P<route>" + "|".join(_ROUTES) + r")\b ?)?"
    r"(?:to (?P<site>affected (?:area|plaques)|left ear|right ear|both ears) )?"
    r"(?:(?P<freq>once daily|twice daily|weekends only|daily|"
    r"q\d+(?:\.\d+)?[hdw]|qd|bid|tid|qid|qod|qhs)\b ?)?"
    r"(?:(?P<when>ac|pc)\b ?)?"
    r"(?:x ?(?P<duration>\d+(?:\.\d+)?) ?(?P<du>days?|d|weeks?|wk|w)\b ?)?"
    r"(?:(?P<prn>prn)(?: (?P<indication>itch|pain|flare|wheeze|nausea))?)?"
)


def _phase(text: str, previous: TaperPhase | None = None) -> TaperPhase:
    match = _PATTERN.fullmatch(text.strip())
    if match is None or not any(match.groupdict().values()):
        raise ParsingError(f"Unsupported or ambiguous instruction phase: {text!r}")
    data: dict[str, Any] = {}
    if previous is not None:
        data = previous.model_dump(
            include={"dose_min", "dose_max", "dose_unit", "route", "body_site"}
        )
    if match["low"]:
        data.update(
            dose_min=float(match["low"]),
            dose_max=float(match["high"] or match["low"]),
            dose_unit=_UNITS[match["unit"]],
        )
    if match["film"]:
        data.update(dose_min=None, dose_max=None, dose_unit=None, route="topical")
    if match["route"]:
        data["route"] = _ROUTES[match["route"]]
        if match["route"] in {"ou", "od", "os"}:
            data["body_site"] = {"ou": "both eyes", "od": "right eye", "os": "left eye"}[
                match["route"]
            ]
    if match["site"]:
        data["body_site"] = match["site"]
    freq = match["freq"]
    if freq:
        if freq in _FREQ:
            value, period = _FREQ[freq]
        else:
            value, period = 1, f"{float(freq[1:-1]):g} " + {"h": "h", "d": "d", "w": "wk"}[freq[-1]]
        data.update(frequency_value=value, frequency_period=period)
        if freq == "qhs":
            data["when"] = ("HS",)
        if freq == "weekends only":
            data["days_of_week"] = ("sat", "sun")
    if match["when"]:
        data["when"] = (match["when"].upper(),)
    if match["duration"]:
        data["duration_days"] = float(match["duration"]) * (7 if match["du"].startswith("w") else 1)
    data.update(is_prn=bool(match["prn"]), prn_indication=match["indication"])
    try:
        return TaperPhase.model_validate(data)
    except ValidationError as exc:
        raise ParsingError(str(exc)) from exc


class SigParser:
    """Parse a bounded grammar by default or validate JSON from a supplied predictor.

    The rule backend rejects unknown content. A neural predictor is opt-in and its
    schema validation cannot guarantee clinical correctness or faithful extraction.
    """

    def __init__(self, predictor: Callable[[str], str] | None = None) -> None:
        self.predictor = predictor

    def parse(self, text: str, *, limit: DoseLimit | None = None) -> SigInstruction:
        """Parse one Sig and attach deterministic exposure findings."""
        if not text.strip() or len(text) > 4096:
            raise ParsingError("Sig must contain 1–4096 characters")
        if self.predictor is not None:
            try:
                result = SigInstruction.model_validate_json(self.predictor(text))
            except (ValidationError, ValueError) as exc:
                raise ParsingError("Predictor returned invalid instruction JSON") from exc
        else:
            normalized = text.lower().strip().replace("appply", "apply").replace("tbalet", "tablet")
            normalized = re.sub(r"\b(i{1,3}|one|two|three|half)(?=tabs?\b)", r"\1 ", normalized)
            normalized = re.sub(
                r"\b(?:i|ii|iii|one|two|three|half)\b", lambda m: _NUMBERS[m[0]], normalized
            )
            normalized = re.sub(r"\s+", " ", normalized)
            parts = re.split(r",? then ", normalized)
            phases: list[TaperPhase] = []
            for part in parts:
                phases.append(_phase(part, phases[-1] if phases else None))
            result = SigInstruction(**phases[0].model_dump(), taper_phases=tuple(phases[1:]))
        return SigInstruction.model_validate(
            {
                **result.model_dump(),
                "source_text": text,
                "safety_flags": validate_instruction(result, limit),
            }
        )

    def parse_batch(self, texts: Sequence[str]) -> list[SigInstruction]:
        """Parse in order; fail on the first unsupported input."""
        return [self.parse(text) for text in texts]


class LocalByT5:
    """Lazy CPU adapter for a local fine-tuned model; never downloads weights."""

    def __init__(self, model_path: Path, *, max_new_tokens: int = 2048) -> None:
        if max_new_tokens < 1:
            raise ValueError("max_new_tokens must be positive")
        self.max_new_tokens = max_new_tokens
        transformers = importlib.import_module("transformers")
        self.tokenizer = transformers.AutoTokenizer.from_pretrained(
            str(model_path), local_files_only=True
        )
        self.model = (
            transformers.AutoModelForSeq2SeqLM.from_pretrained(
                str(model_path), local_files_only=True
            )
            .to("cpu")
            .eval()
        )

    def __call__(self, text: str) -> str:
        torch = importlib.import_module("torch")
        inputs = self.tokenizer(text, return_tensors="pt")
        with torch.inference_mode():
            tokens = self.model.generate(
                **inputs, do_sample=False, num_beams=1, max_new_tokens=self.max_new_tokens
            )
        return str(self.tokenizer.decode(tokens[0], skip_special_tokens=True))


def train(
    model_path: Path,
    pairs: Sequence[tuple[str, str]],
    output: Path,
    *,
    seed: int = 42,
    epochs: float = 1,
    gradient_accumulation_steps: int = 1,
) -> None:
    """Fine-tune local seq2seq weights on supplied JSON pairs (requires neural extra).

    Decoding is deterministic but not grammar-constrained in v0.1; invalid model
    output is rejected by SigParser. Training is an experimental integration.
    """
    if not pairs or epochs <= 0 or gradient_accumulation_steps < 1:
        raise ValueError("training requires nonempty pairs, positive epochs and accumulation")
    for _, target in pairs:
        SigInstruction.model_validate_json(target)
    transformers = importlib.import_module("transformers")
    transformers.set_seed(seed)
    tokenizer = transformers.AutoTokenizer.from_pretrained(str(model_path), local_files_only=True)
    model = transformers.AutoModelForSeq2SeqLM.from_pretrained(
        str(model_path), local_files_only=True
    )
    examples = []
    for text, target in pairs:
        example = tokenizer(text)
        example["labels"] = tokenizer(text_target=target)["input_ids"]
        examples.append(example)
    args = transformers.Seq2SeqTrainingArguments(
        output_dir=str(output),
        seed=seed,
        data_seed=seed,
        num_train_epochs=epochs,
        gradient_accumulation_steps=gradient_accumulation_steps,
        per_device_train_batch_size=1,
        report_to=[],
        use_cpu=True,
    )
    trainer = transformers.Seq2SeqTrainer(
        model=model,
        args=args,
        train_dataset=examples,
        data_collator=transformers.DataCollatorForSeq2Seq(tokenizer=tokenizer, model=model),
    )
    trainer.train()
    trainer.save_model(str(output))
    tokenizer.save_pretrained(str(output))
