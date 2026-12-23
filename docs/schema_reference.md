# Schema reference

All models reject extra fields and nonfinite numbers. Models are immutable; ordered
collections are tuples in Python and arrays in JSON. Numeric dose/duration fields
reject strings and booleans. FHIR frequency is a positive integer.

| Field | Type / meaning |
| --- | --- |
| dose_min, dose_max | Positive float or null; both present or both unknown; max ≥ min |
| dose_unit | Canonical supported unit or null; numeric dose requires a unit |
| route | oral, topical, ophthalmic, subcutaneous, inhalation, otic, or null |
| frequency_value | Positive integer occurrences per period or null |
| frequency_period | Positive number and h/d/wk separated by a space, e.g. `12 h`; null with unknown frequency |
| duration_days | Positive float or null; never inferred from quantity |
| body_site | Text or null; eye laterality preserved |
| is_prn | Strict boolean, default false |
| prn_indication | Text or null; requires is_prn true |
| days_of_week | Unique mon/tue/wed/thu/fri/sat/sun sequence; weekends preserved as sat/sun |
| when | FHIR timing codes AC, PC, HS |
| source_text | SigInstruction only: original unmodified input text or null |
| taper_phases | SigInstruction only: ordered subsequent TaperPhase objects |
| safety_flags | SigInstruction only: code, severity, message, optional 1-based phase |

`frequency_value=2, frequency_period="1 d"` means twice per day;
`frequency_value=1, frequency_period="14 d"` means once every two weeks.
No frequency is inferred when absent. Thin layer/film keeps numeric dose unknown.
Routes are normalized local names; serialization uses FHIR concept text, not an
assertion that these strings are SNOMED CT or NCI codes.

Use `SigInstruction.model_json_schema()` for the machine-readable schema and
`instruction.phases()` for the initial and subsequent phases together. Schema
validation enforces internal consistency, not clinical plausibility or extraction
correctness. Pharmacologic dose limits require separate context.
