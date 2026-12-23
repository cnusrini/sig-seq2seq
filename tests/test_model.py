# SPDX-License-Identifier: Apache-2.0
"""Golden extraction examples and adversarial unsupported instructions."""

import json
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from sig_seq2seq import SigParser
from sig_seq2seq.exceptions import ParsingError
from sig_seq2seq.model import LocalByT5, train


@pytest.mark.parametrize(
    "text,expected",
    [
        (
            "Take ii tabs po q12h x 7d",
            {
                "dose_min": 2,
                "dose_unit": "{tbl}",
                "route": "oral",
                "frequency_value": 1,
                "frequency_period": "12 h",
                "duration_days": 7,
            },
        ),
        (
            "1-2 gtts ou qid prn itch",
            {
                "dose_min": 1,
                "dose_max": 2,
                "body_site": "both eyes",
                "is_prn": True,
                "prn_indication": "itch",
            },
        ),
        ("half tablet po qod", {"dose_min": 0.5, "frequency_period": "2 d"}),
        ("two puffs inhalation qhs", {"dose_min": 2, "when": ("HS",)}),
        ("1tab po bid ac", {"dose_unit": "{tbl}", "when": ("AC",)}),
        ("1 capsule po qd pc", {"dose_unit": "{cap}", "when": ("PC",)}),
        ("1 mcg sc q2w", {"dose_unit": "ug", "frequency_period": "2 wk"}),
        ("1 gtt od tid", {"body_site": "right eye"}),
        ("1 gtt os tid", {"body_site": "left eye"}),
        ("1 gtt otic to left ear qd", {"body_site": "left ear", "route": "otic"}),
        ("1 tbalet po qd", {"dose_unit": "{tbl}"}),
        (
            "appply thin layer to affected plaques bid x 2 weeks, "
            "then once daily x 1 week, then weekends only prn flare",
            {"dose_min": None, "route": "topical", "duration_days": 14},
        ),
    ],
)
def test_golden(text, expected):
    result = SigParser().parse(text)
    for field, value in expected.items():
        assert getattr(result, field) == value
    assert result.source_text == text


def test_taper_inheritance():
    result = SigParser().parse("Take 2 tabs po bid x 7d, then 1 tabs qd x 3d")
    assert result.taper_phases[0].dose_min == 1
    assert result.taper_phases[0].route == "oral"
    assert result.taper_phases[0].duration_days == 3
    assert result.taper_phases[0].dose_unit == "{tbl}"
    topical = SigParser().parse("Apply thin film top bid, then once daily")
    assert topical.taper_phases[0].dose_min is None
    assert topical.taper_phases[0].route == "topical"
    assert SigParser().parse_batch(["1mg po qd", "2mg po qd"])[1].dose_min == 2


@pytest.mark.parametrize(
    "text",
    [
        "",
        " ",
        "a" * 4097,
        "take as directed",
        "take 1 tab po qd except Monday",
        "1-0 mg po bid",
        "1 mg po q0h",
        "1 mg po qd stop if dizzy",
        "inject 300 mg at weeks 0,1,2",
        "1.5-1 mg po bid",
        "apply",
        "1 tablet po every day",
        "1 mg po bid, then",
        "1 mg po bid then nonsense",
    ],
)
def test_reject_unsupported(text):
    with pytest.raises(ParsingError):
        SigParser().parse(text)


def test_neural_output_validation():
    result = SigParser(lambda _: '{"dose_min": 1, "dose_max": 1, "dose_unit": "mg"}').parse(
        "unstructured"
    )
    assert result.dose_min == 1
    for invalid in ["not json", '{"dose_min": -1}', '{"extra": 1}', "[]"]:
        with pytest.raises(ParsingError):
            SigParser(lambda _, value=invalid: value).parse("text")


def test_local_adapter_contract(monkeypatch):
    tokenizer = MagicMock(return_value={"input_ids": [4]})
    tokenizer.decode.return_value = '{"route": "oral"}'
    model = MagicMock()
    model.to.return_value.eval.return_value = model
    model.generate.return_value = [[4, 5]]
    library = SimpleNamespace(
        AutoTokenizer=SimpleNamespace(from_pretrained=MagicMock(return_value=tokenizer)),
        AutoModelForSeq2SeqLM=SimpleNamespace(from_pretrained=MagicMock(return_value=model)),
    )
    monkeypatch.setattr(
        "sig_seq2seq.model.importlib.import_module",
        lambda name: (
            library if name == "transformers" else SimpleNamespace(inference_mode=nullcontext)
        ),
    )
    assert LocalByT5(Path("local"))("take 1 mg") == '{"route": "oral"}'
    assert library.AutoTokenizer.from_pretrained.call_args.kwargs["local_files_only"]
    assert model.generate.call_args.kwargs["do_sample"] is False


def test_training_contract_and_invalid_targets(monkeypatch, tmp_path):
    library = MagicMock()
    library.AutoTokenizer.from_pretrained.return_value.return_value = {"input_ids": [1, 2]}
    monkeypatch.setattr("sig_seq2seq.model.importlib.import_module", lambda _: library)
    for pairs, kwargs in [
        ([], {}),
        ([("x", "{}")], {"epochs": 0}),
        ([("x", "{}")], {"gradient_accumulation_steps": 0}),
    ]:
        with pytest.raises(ValueError):
            train(tmp_path, pairs, tmp_path, **kwargs)
    with pytest.raises(ValueError):
        train(tmp_path, [("x", "bad JSON")], tmp_path)
    train(
        tmp_path,
        [("1mg po qd", json.dumps({"dose_min": 1, "dose_max": 1, "dose_unit": "mg"}))],
        tmp_path / "output",
        seed=7,
        gradient_accumulation_steps=2,
    )
    library.set_seed.assert_called_once_with(7)
    assert library.Seq2SeqTrainingArguments.call_args.kwargs["gradient_accumulation_steps"] == 2
    library.Seq2SeqTrainer.return_value.train.assert_called_once()
    library.Seq2SeqTrainer.return_value.save_model.assert_called_once()


def test_invalid_generation_limit():
    with pytest.raises(ValueError):
        LocalByT5(Path("unused"), max_new_tokens=0)
