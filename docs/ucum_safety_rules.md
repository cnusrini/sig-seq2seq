# Unit and exposure checks

This is a deliberately limited conversion table, based on the
[UCUM specification](https://ucum.org/ucum), not a complete UCUM parser or terminology
service. It handles mass (ug/mg/g), volume (mL), and tablet/capsule/drop/puff counts.
UCUM annotations are dimensionless in formal dimensional algebra; this package
keeps each count annotation semantically distinct to prevent meaningless conversions.

Mass conversions use explicit factors relative to mg. `convert` rejects unknown
units, incompatible dimensions, negative/nonfinite values, and overflow. `mg` to
`mL` requires a concentration and is rejected; tablets to mg requires drug strength
and is rejected. No density, drop volume, patient weight, or product strength is
inferred. Pint is not required for this explicit bounded table.

`DoseLimit(max_daily, unit)` contains a caller-supplied contextual daily maximum.
The caller is responsible for matching the drug, route, patient, and clinical
scenario. Examples use synthetic limits; the package contains no clinical dosing
recommendations or monograph database.

Each phase uses dose_max × frequency_value / min(period_days, 1). This conservative
administration-day ceiling avoids averaging long-interval doses or weekend doses
into smaller daily exposures. PRN uses the stated upper frequency. Unknown dose or
frequency is unassessable. Bilateral eye/ear dosing is flagged rather than assumed
to be a total dose across both sites. This ceiling is not a pharmacokinetic model.

| Flag | Meaning |
| --- | --- |
| NO_DOSE_LIMIT | No supplied limit; clinical safety is unassessed |
| INCOMPLETE_EXPOSURE | Dose/frequency missing; cannot compute exposure |
| SITE_MULTIPLICITY_UNASSESSED | Bilateral dosing needs per-site interpretation |
| INCOMPATIBLE_LIMIT | Units/context prevent a comparison |
| EXPOSURE_OVERFLOW | Exposure exceeds supported floating-point range; cannot assess |
| MAX_DAILY_EXCEEDED | Upper exposure exceeds the supplied limit |

Flags are findings, not an approval decision. A zero-flag result only means that
these limited checks found no issue with the provided data and limit. It cannot
establish safety, catch transcription mistakes by itself, or validate the chosen
limit. Pediatric mg/kg dosing, topical potency/duration rules, and drug lookup are
future work and currently rejected or outside this API.
