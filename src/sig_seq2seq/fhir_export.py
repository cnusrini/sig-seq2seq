# SPDX-License-Identifier: Apache-2.0
"""Strict mapping of a documented Dosage subset for FHIR R4 and R5.

Dosage is a datatype, not a standalone resource. Unknown fields are rejected on
import rather than silently discarded. Text route/site concepts are valid FHIR
CodeableConcepts; no unverified terminology codes are invented.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from sig_seq2seq.exceptions import FHIRMappingError
from sig_seq2seq.schema import SigInstruction, TaperPhase

Version = Literal["R4", "R5"]
_UCUM = "http://unitsofmeasure.org"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class _Concept(_Strict):
    text: str


class _Quantity(_Strict):
    value: float = Field(gt=0)
    unit: str
    system: Literal["http://unitsofmeasure.org"]
    code: str


class _Range(_Strict):
    low: _Quantity
    high: _Quantity


class _Dose(_Strict):
    doseQuantity: _Quantity | None = None
    doseRange: _Range | None = None


class _Repeat(_Strict):
    frequency: int | None = Field(default=None, gt=0)
    period: float | None = Field(default=None, gt=0)
    periodUnit: Literal["h", "d", "wk"] | None = None
    boundsDuration: _Quantity | None = None
    dayOfWeek: list[str] = Field(default_factory=list)
    when: list[str] = Field(default_factory=list)


class _Timing(_Strict):
    repeat: _Repeat


class _Dosage(_Strict):
    sequence: int = Field(gt=0)
    text: str | None = None
    timing: _Timing | None = None
    route: _Concept | None = None
    site: _Concept | None = None
    doseAndRate: list[_Dose] = Field(default_factory=list)
    asNeededBoolean: bool | None = None
    asNeededCodeableConcept: _Concept | None = None
    asNeeded: bool | None = None
    asNeededFor: list[_Concept] = Field(default_factory=list)


def _version(version: str) -> None:
    if version not in {"R4", "R5"}:
        raise FHIRMappingError("version must be R4 or R5")


def _quantity(value: float, unit: str) -> dict[str, Any]:
    return {"value": value, "unit": unit, "system": _UCUM, "code": unit}


def to_fhir(instruction: SigInstruction, *, version: Version = "R4") -> list[dict[str, Any]]:
    """Serialize phases as ordered Dosage objects, with version-specific PRN fields."""
    _version(version)
    output: list[dict[str, Any]] = []
    for index, phase in enumerate(instruction.phases(), start=1):
        if phase.dose_unit is not None and phase.dose_min is None:
            raise FHIRMappingError("a unit without a numeric dose is outside the export subset")
        dosage: dict[str, Any] = {"sequence": index}
        if index == 1 and instruction.source_text is not None:
            dosage["text"] = instruction.source_text
        if phase.route is not None:
            dosage["route"] = {"text": phase.route}
        if phase.body_site is not None:
            dosage["site"] = {"text": phase.body_site}
        if (
            phase.dose_min is not None
            and phase.dose_max is not None
            and phase.dose_unit is not None
        ):
            low = _quantity(phase.dose_min, phase.dose_unit)
            high = _quantity(phase.dose_max, phase.dose_unit)
            dosage["doseAndRate"] = [
                {"doseQuantity": low} if low == high else {"doseRange": {"low": low, "high": high}}
            ]
        repeat: dict[str, Any] = {}
        if phase.frequency_period is not None:
            period, unit = phase.frequency_period.split()
            repeat.update(frequency=phase.frequency_value, period=float(period), periodUnit=unit)
        if phase.duration_days is not None:
            repeat["boundsDuration"] = _quantity(phase.duration_days, "d")
        if phase.days_of_week:
            repeat["dayOfWeek"] = list(phase.days_of_week)
        if phase.when:
            repeat["when"] = list(phase.when)
        if repeat:
            dosage["timing"] = {"repeat": repeat}
        if version == "R4":
            if phase.prn_indication is not None:
                dosage["asNeededCodeableConcept"] = {"text": phase.prn_indication}
            else:
                dosage["asNeededBoolean"] = phase.is_prn
        else:
            dosage["asNeeded"] = phase.is_prn
            if phase.prn_indication is not None:
                dosage["asNeededFor"] = [{"text": phase.prn_indication}]
        output.append(dosage)
    return output


def _read_phase(dosage: _Dosage, version: Version) -> TaperPhase:
    data: dict[str, Any] = {}
    if dosage.route:
        data["route"] = dosage.route.text
    if dosage.site:
        data["body_site"] = dosage.site.text
    if len(dosage.doseAndRate) > 1:
        raise ValueError("multiple doseAndRate entries are unsupported")
    if dosage.doseAndRate:
        dose = dosage.doseAndRate[0]
        if (dose.doseQuantity is None) == (dose.doseRange is None):
            raise ValueError("exactly one of doseQuantity and doseRange is required")
        if dose.doseRange:
            low, high = dose.doseRange.low, dose.doseRange.high
        else:
            assert dose.doseQuantity is not None
            low = high = dose.doseQuantity
        if low.code != high.code or low.unit != low.code or high.unit != high.code:
            raise ValueError("quantity units must use identical canonical UCUM codes")
        data.update(dose_min=low.value, dose_max=high.value, dose_unit=low.code)
    if dosage.timing:
        repeat = dosage.timing.repeat
        if repeat.period is not None and repeat.periodUnit is not None:
            data["frequency_period"] = f"{repeat.period:g} {repeat.periodUnit}"
        elif repeat.period is not None or repeat.periodUnit is not None:
            raise ValueError("period and periodUnit must both be supplied")
        data.update(
            frequency_value=repeat.frequency,
            days_of_week=tuple(repeat.dayOfWeek),
            when=tuple(repeat.when),
        )
        if repeat.boundsDuration:
            bound = repeat.boundsDuration
            if bound.code != "d" or bound.unit != "d":
                raise ValueError("boundsDuration must be expressed in days")
            data["duration_days"] = bound.value
    if version == "R4":
        if dosage.asNeeded is not None or dosage.asNeededFor:
            raise ValueError("R5 PRN fields in R4 Dosage")
        if dosage.asNeededBoolean is not None and dosage.asNeededCodeableConcept is not None:
            raise ValueError("multiple asNeeded[x] choices")
        data["is_prn"] = dosage.asNeededBoolean or dosage.asNeededCodeableConcept is not None
        if dosage.asNeededCodeableConcept:
            data["prn_indication"] = dosage.asNeededCodeableConcept.text
    else:
        if dosage.asNeededBoolean is not None or dosage.asNeededCodeableConcept is not None:
            raise ValueError("R4 PRN fields in R5 Dosage")
        if len(dosage.asNeededFor) > 1:
            raise ValueError("multiple PRN indications are unsupported")
        data["is_prn"] = (
            dosage.asNeeded if dosage.asNeeded is not None else bool(dosage.asNeededFor)
        )
        if dosage.asNeededFor:
            data["prn_indication"] = dosage.asNeededFor[0].text
    return TaperPhase.model_validate(data)


def from_fhir(dosages: list[dict[str, Any]], *, version: Version = "R4") -> SigInstruction:
    """Import only the supported subset; reject loss, invalid choices and ordering."""
    _version(version)
    try:
        if not dosages:
            raise ValueError("at least one Dosage is required")
        parsed = [_Dosage.model_validate(dosage) for dosage in dosages]
        if [item.sequence for item in parsed] != list(range(1, len(parsed) + 1)):
            raise ValueError("Dosage sequence must be contiguous and ordered from 1")
        if any(item.text is not None for item in parsed[1:]):
            raise ValueError("per-phase text is not representable")
        phases = [_read_phase(dosage, version) for dosage in parsed]
        return SigInstruction(
            **phases[0].model_dump(), source_text=parsed[0].text, taper_phases=tuple(phases[1:])
        )
    except (ValidationError, ValueError, TypeError) as exc:
        raise FHIRMappingError(str(exc)) from exc
