# SPDX-License-Identifier: Apache-2.0
"""FHIR choices, versions and strict rejection of unrepresentable content."""

from copy import deepcopy

import pytest

from sig_seq2seq import SigInstruction, SigParser, TaperPhase
from sig_seq2seq.exceptions import FHIRMappingError
from sig_seq2seq.fhir_export import from_fhir, to_fhir


@pytest.mark.parametrize("version", ["R4", "R5"])
@pytest.mark.parametrize(
    "text",
    [
        "1-2 gtts ou qid x 7d prn itch",
        "Take 1 mg po qd",
        "Apply thin layer top bid x 14d, then once daily x 7d, then weekends only prn flare",
        "1 tabs po qhs",
        "1 mg po bid ac",
        "1mg po q2w prn",
    ],
)
def test_round_trip(version, text):
    original = SigParser().parse(text)
    data = to_fhir(original, version=version)
    assert "resourceType" not in data[0]
    restored = from_fhir(data, version=version)
    assert restored.phases() == original.phases()
    assert restored.source_text == text
    assert not restored.safety_flags
    assert to_fhir(restored, version=version) == data


def test_sparse_and_timing():
    assert from_fhir(to_fhir(SigInstruction())).phases() == (TaperPhase(),)
    for phase in [
        TaperPhase(duration_days=3),
        TaperPhase(days_of_week=("sat",)),
        TaperPhase(when=("HS",)),
    ]:
        instruction = SigInstruction(**phase.model_dump())
        assert from_fhir(to_fhir(instruction)).phases() == instruction.phases()
    assert from_fhir([{"sequence": 1, "asNeededFor": [{"text": "pain"}]}], version="R5").is_prn


def test_version_specific_prn(instruction):
    r4 = to_fhir(instruction)[0]
    assert r4["asNeededCodeableConcept"] == {"text": "itch"}
    assert "asNeededBoolean" not in r4
    r5 = to_fhir(instruction, version="R5")[0]
    assert r5["asNeeded"] is True
    assert r5["asNeededFor"] == [{"text": "itch"}]
    with pytest.raises(FHIRMappingError):
        from_fhir([r4], version="R5")
    with pytest.raises(FHIRMappingError):
        from_fhir([r5])
    with pytest.raises(FHIRMappingError):
        to_fhir(instruction, version="R3")
    with pytest.raises(FHIRMappingError):
        from_fhir([r4], version="R3")


@pytest.mark.parametrize(
    "data",
    [
        [],
        [{}],
        [{"sequence": 0}],
        [{"sequence": 2}],
        [{"sequence": 1, "modifierExtension": []}],
        [{"sequence": 1, "route": {"coding": []}}],
        [{"sequence": 1, "asNeededBoolean": True, "asNeededCodeableConcept": {"text": "pain"}}],
        [{"sequence": 1, "doseAndRate": [{}]}],
        [{"sequence": 1, "doseAndRate": [{}, {}]}],
        [{"sequence": 1, "timing": {"repeat": {"frequency": 1}}}],
        [{"sequence": 1, "timing": {"repeat": {"period": 1}}}],
        [{"sequence": 1, "timing": {"repeat": {"periodUnit": "d"}}}],
        [{"sequence": 1}, {"sequence": 2, "text": "special instructions"}],
    ],
)
def test_reject_unsupported(data):
    with pytest.raises(FHIRMappingError):
        from_fhir(data)


@pytest.mark.parametrize(
    "change", ["mixed_units", "display_unit", "negative", "extra", "choices", "bounds"]
)
def test_invalid_quantities(instruction, change):
    data = to_fhir(instruction)
    quantity = data[0]["doseAndRate"][0]["doseRange"]["low"]
    if change == "mixed_units":
        quantity["code"] = "mg"
    elif change == "display_unit":
        quantity["unit"] = "drops"
    elif change == "negative":
        quantity["value"] = -1
    elif change == "extra":
        quantity["comparator"] = "<"
    elif change == "choices":
        data[0]["doseAndRate"][0]["doseQuantity"] = deepcopy(quantity)
    else:
        data[0]["timing"]["repeat"]["boundsDuration"]["code"] = "wk"
    with pytest.raises(FHIRMappingError):
        from_fhir(data)


@pytest.mark.parametrize(
    "data",
    [
        {"asNeededFor": [{"text": "a"}, {"text": "b"}]},
        {"asNeeded": False, "asNeededFor": [{"text": "pain"}]},
    ],
)
def test_r5_invalid_prn(data):
    with pytest.raises(FHIRMappingError):
        from_fhir([{"sequence": 1, **data}], version="R5")


def test_unit_without_numeric_dose_cannot_be_lost():
    with pytest.raises(FHIRMappingError):
        to_fhir(SigInstruction(dose_unit="{tbl}"))
