# SPDX-License-Identifier: Apache-2.0
"""Known conversions, worst-case exposure, and missing context behavior."""

import pytest

from sig_seq2seq import (
    DoseLimit,
    SigInstruction,
    SigParser,
    TaperPhase,
    convert,
    validate_instruction,
)
from sig_seq2seq.exceptions import UnitValidationError


@pytest.mark.parametrize(
    "value,source,target,expected",
    [(1, "g", "mg", 1000), (1000, "ug", "mg", 1), (1, "mL", "mL", 1), (2, "{tbl}", "{tbl}", 2)],
)
def test_conversions(value, source, target, expected):
    assert convert(value, source, target) == expected


@pytest.mark.parametrize(
    "value,source,target",
    [
        (1, "{tbl}", "{puff}"),
        (1, "mg", "mL"),
        (1, "IU", "mg"),
        (1, "g", "bad"),
        (-1, "mg", "mg"),
        (float("nan"), "mg", "mg"),
        (1e308, "g", "ug"),
    ],
)
def test_invalid_conversion(value, source, target):
    with pytest.raises(UnitValidationError):
        convert(value, source, target)


@pytest.mark.parametrize("value", [0, -1, float("inf"), float("nan")])
def test_invalid_limit(value):
    with pytest.raises(UnitValidationError):
        DoseLimit(value, "mg")


def test_unknown_limit_unit():
    with pytest.raises(UnitValidationError):
        DoseLimit(1, "unknown")


def test_daily_range_and_boundary():
    parser = SigParser()
    assert not parser.parse("Take 1-2 mg po q6h", limit=DoseLimit(8, "mg")).safety_flags
    flags = parser.parse("Take 1-2 mg po q6h prn pain", limit=DoseLimit(7, "mg")).safety_flags
    assert flags[0].code == "MAX_DAILY_EXCEEDED"
    assert flags[0].phase == 1
    assert not parser.parse("Take 1 mg po qd", limit=DoseLimit(0.001, "g")).safety_flags


def test_each_taper_phase_checked_and_long_intervals_not_averaged():
    result = SigParser().parse(
        "Take 10 mg po q2w, then 20 mg po weekends only", limit=DoseLimit(9, "mg")
    )
    assert [flag.phase for flag in result.safety_flags] == [1, 2]
    assert result.taper_phases[0].days_of_week == ("sat", "sun")


def test_missing_context():
    assert validate_instruction(SigInstruction())[0].code == "NO_DOSE_LIMIT"
    assert (
        validate_instruction(SigInstruction(), DoseLimit(1, "mg"))[0].code == "INCOMPLETE_EXPOSURE"
    )
    result = SigParser().parse("1 tabs po qd", limit=DoseLimit(5, "mg"))
    assert result.safety_flags[0].code == "INCOMPATIBLE_LIMIT"
    result = SigInstruction(taper_phases=(TaperPhase(),))
    assert [flag.phase for flag in validate_instruction(result)][1:] == [1, 2]


def test_bilateral_dose_is_not_assumed_total():
    result = SigParser().parse("1-2 gtts ou qid", limit=DoseLimit(8, "{drop}"))
    assert result.safety_flags[0].code == "SITE_MULTIPLICITY_UNASSESSED"


@pytest.mark.parametrize("frequency", [2, 10**1000])
def test_exposure_overflow_is_reported(frequency):
    instruction = SigInstruction(
        dose_min=1e308,
        dose_max=1e308,
        dose_unit="mg",
        frequency_value=frequency,
        frequency_period="1 d",
    )
    assert validate_instruction(instruction, DoseLimit(1, "mg"))[0].code == "EXPOSURE_OVERFLOW"
