# SPDX-License-Identifier: Apache-2.0
"""Schema rejects values that could corrupt exposure calculations."""

import pytest
from pydantic import ValidationError

from sig_seq2seq.schema import SigInstruction, TaperPhase, period_days


@pytest.mark.parametrize(
    "data",
    [
        {"dose_min": 1},
        {"dose_max": 1},
        {"dose_min": 2, "dose_max": 1, "dose_unit": "mg"},
        {"dose_min": 1, "dose_max": 1},
        {"dose_unit": "MG"},
        {"dose_min": float("nan"), "dose_max": 1, "dose_unit": "mg"},
        {"dose_min": 0, "dose_max": 1, "dose_unit": "mg"},
        {"duration_days": float("inf")},
        {"duration_days": -1},
        {"route": "unknown"},
        {"frequency_value": 1},
        {"frequency_period": "1 d"},
        {"frequency_value": 0, "frequency_period": "1 d"},
        {"frequency_value": 1.5, "frequency_period": "1 d"},
        {"frequency_value": True, "frequency_period": "1 d"},
        {"frequency_value": 1, "frequency_period": "0 d"},
        {"prn_indication": "pain"},
        {"extra": 4},
        {"is_prn": "false"},
        {"days_of_week": ("sat", "sat")},
    ],
)
def test_invalid(data):
    with pytest.raises(ValidationError):
        TaperPhase.model_validate(data)


@pytest.mark.parametrize("period", ["0 d", "1 month", "bad", "-2 d", "inf d"])
def test_period_invalid(period):
    with pytest.raises(ValueError):
        period_days(period)


def test_periods_and_immutability():
    assert period_days("12 h") == 0.5
    assert period_days("2 wk") == 14
    assert period_days("1 d") == 1
    item = SigInstruction()
    assert item.phases() == (TaperPhase(),)
    with pytest.raises(ValidationError):
        item.route = "oral"


@pytest.mark.parametrize("period", ["9" * 308 + " wk", "0." + "0" * 322 + "5 h"])
def test_period_numeric_range(period):
    with pytest.raises(ValueError):
        period_days(period)


@pytest.mark.parametrize(
    "data", [{"dose_min": "1", "dose_max": 1, "dose_unit": "mg"}, {"duration_days": True}]
)
def test_numeric_values_are_strict(data):
    with pytest.raises(ValidationError):
        TaperPhase.model_validate(data)
