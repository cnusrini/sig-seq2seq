# SPDX-License-Identifier: Apache-2.0
"""Validated, immutable instruction models. Missing values remain unknown."""

from __future__ import annotations

import math
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Route = Literal["oral", "topical", "ophthalmic", "subcutaneous", "inhalation", "otic"]
UNITS = frozenset({"{tbl}", "{cap}", "mg", "ug", "mL", "g", "{drop}", "{puff}"})


def period_days(period: str) -> float:
    """Convert a supported positive period (e.g. '12 h', '14 d') to days."""
    match = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?) (h|d|wk)", period)
    if match is None or not math.isfinite(float(match[1])) or float(match[1]) <= 0:
        raise ValueError("frequency_period must be a positive number followed by h, d, or wk")
    days = float(match[1]) * {"h": 1 / 24, "d": 1, "wk": 7}[match[2]]
    if not math.isfinite(days) or days <= 0:
        raise ValueError("frequency period is outside the supported numeric range")
    return days


class SafetyFlag(BaseModel):
    """A finding, never a certification that an instruction is safe."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    code: str
    severity: Literal["info", "warning", "error"]
    message: str
    phase: int | None = None


class TaperPhase(BaseModel):
    """A single administration phase with explicit or unknown dose and frequency."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)
    dose_min: float | None = Field(default=None, gt=0, strict=True)
    dose_max: float | None = Field(default=None, gt=0, strict=True)
    dose_unit: str | None = None
    route: Route | None = None
    frequency_value: int | None = Field(default=None, gt=0, strict=True)
    frequency_period: str | None = None
    duration_days: float | None = Field(default=None, gt=0, strict=True)
    body_site: str | None = None
    is_prn: bool = Field(default=False, strict=True)
    prn_indication: str | None = None
    days_of_week: tuple[Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"], ...] = ()
    when: tuple[Literal["AC", "PC", "HS"], ...] = ()

    @model_validator(mode="after")
    def check_consistency(self) -> TaperPhase:
        """Reject contradictory quantities and incomplete frequency pairs."""
        if (self.dose_min is None) != (self.dose_max is None):
            raise ValueError("dose_min and dose_max must both be set or both be unknown")
        if self.dose_min is not None:
            if self.dose_max is not None and self.dose_max < self.dose_min:
                raise ValueError("dose_max must be >= dose_min")
            if self.dose_unit is None:
                raise ValueError("a numeric dose requires a dose_unit")
        if self.dose_unit is not None and self.dose_unit not in UNITS:
            raise ValueError("unsupported dose_unit")
        if (self.frequency_value is None) != (self.frequency_period is None):
            raise ValueError("frequency_value and frequency_period must both be provided")
        if self.frequency_period is not None:
            period_days(self.frequency_period)
        if self.prn_indication is not None and not self.is_prn:
            raise ValueError("prn_indication requires is_prn")
        if len(set(self.days_of_week)) != len(self.days_of_week):
            raise ValueError("days_of_week must be unique")
        return self


class SigInstruction(TaperPhase):
    """Initial phase plus subsequent phases, source text, and assessment findings."""

    source_text: str | None = None
    taper_phases: tuple[TaperPhase, ...] = ()
    safety_flags: tuple[SafetyFlag, ...] = ()

    def phases(self) -> tuple[TaperPhase, ...]:
        """Return the initial phase followed by subsequent phases in order."""
        first = TaperPhase.model_validate(self.model_dump(include=set(TaperPhase.model_fields)))
        return (first, *self.taper_phases)
