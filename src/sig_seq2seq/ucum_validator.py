# SPDX-License-Identifier: Apache-2.0
"""Small, explicit UCUM subset. Count annotations are kept semantically distinct."""

from __future__ import annotations

import math
from dataclasses import dataclass

from sig_seq2seq.exceptions import UnitValidationError
from sig_seq2seq.schema import SafetyFlag, SigInstruction, period_days

# UCUM annotations alone are dimensionless; converting tablets into puffs would still
# be clinically meaningless. This subset deliberately forbids that conversion.
_FACTORS = {
    "ug": ("mass", 0.001),
    "mg": ("mass", 1.0),
    "g": ("mass", 1000.0),
    "mL": ("volume", 1.0),
    "{tbl}": ("tablet", 1.0),
    "{cap}": ("capsule", 1.0),
    "{drop}": ("drop", 1.0),
    "{puff}": ("puff", 1.0),
}


def convert(value: float, source: str, target: str) -> float:
    """Convert compatible units; never infer density, concentration, or strength."""
    if not math.isfinite(value) or value < 0:
        raise UnitValidationError("quantity must be finite and nonnegative")
    if source not in _FACTORS or target not in _FACTORS:
        raise UnitValidationError("unsupported unit")
    source_dim, source_factor = _FACTORS[source]
    target_dim, target_factor = _FACTORS[target]
    if source_dim != target_dim:
        raise UnitValidationError(f"incompatible units: {source} and {target}")
    result = value * source_factor / target_factor
    if not math.isfinite(result):
        raise UnitValidationError("conversion overflow")
    return result


@dataclass(frozen=True)
class DoseLimit:
    """Caller-supplied maximum per day, in the same drug/route/context as the Sig.

    This package does not supply clinical monographs or choose limits for patients.
    """

    max_daily: float
    unit: str

    def __post_init__(self) -> None:
        if not math.isfinite(self.max_daily) or self.max_daily <= 0:
            raise UnitValidationError("max_daily must be finite and positive")
        convert(1, self.unit, self.unit)


def validate_instruction(
    instruction: SigInstruction, limit: DoseLimit | None = None
) -> tuple[SafetyFlag, ...]:
    """Assess each phase using worst-case daily exposure; flag missing context."""
    flags: list[SafetyFlag] = []
    if limit is None:
        flags.append(
            SafetyFlag(
                code="NO_DOSE_LIMIT",
                severity="warning",
                message="No daily dose limit supplied; clinical safety is unassessed.",
            )
        )
    for index, phase in enumerate(instruction.phases(), start=1):
        if (
            phase.dose_max is None
            or phase.dose_unit is None
            or phase.frequency_value is None
            or phase.frequency_period is None
        ):
            flags.append(
                SafetyFlag(
                    code="INCOMPLETE_EXPOSURE",
                    severity="warning",
                    message="Dose or frequency is unknown; daily exposure cannot be assessed.",
                    phase=index,
                )
            )
            continue
        if phase.body_site in {"both eyes", "both ears"}:
            flags.append(
                SafetyFlag(
                    code="SITE_MULTIPLICITY_UNASSESSED",
                    severity="warning",
                    message=(
                        "Bilateral administration needs an explicit per-site dose interpretation."
                    ),
                    phase=index,
                )
            )
            continue
        # Long intervals express average exposure, not the peak administration day.
        # Calendar subsets (weekends) likewise must not reduce peak daily exposure.
        try:
            daily = (
                phase.dose_max * phase.frequency_value / min(period_days(phase.frequency_period), 1)
            )
            if not math.isfinite(daily):
                raise OverflowError
        except OverflowError:
            flags.append(
                SafetyFlag(
                    code="EXPOSURE_OVERFLOW",
                    severity="warning",
                    message="Daily exposure exceeds the supported numeric range.",
                    phase=index,
                )
            )
            continue
        if limit is not None:
            try:
                exposure = convert(daily, phase.dose_unit, limit.unit)
            except UnitValidationError:
                flags.append(
                    SafetyFlag(
                        code="INCOMPATIBLE_LIMIT",
                        severity="warning",
                        message=(
                            "Dose and limit units cannot be compared without additional context."
                        ),
                        phase=index,
                    )
                )
                continue
            if exposure > limit.max_daily:
                flags.append(
                    SafetyFlag(
                        code="MAX_DAILY_EXCEEDED",
                        severity="error",
                        message=(
                            f"Upper daily exposure {exposure:g} {limit.unit} exceeds "
                            f"supplied limit {limit.max_daily:g} {limit.unit}."
                        ),
                        phase=index,
                    )
                )
    return tuple(flags)
