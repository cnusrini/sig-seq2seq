# FHIR mapping

Primary references: [FHIR R4 Dosage](https://hl7.org/fhir/R4/dosage.html) and
[FHIR R5 Dosage](https://hl7.org/fhir/R5/dosage.html). `to_fhir` returns a list of
Dosage datatypes; `from_fhir` imports the strict subset documented here. These are
not standalone FHIR resources; callers place them in a resource's dosage field.
Full resource/profile validation belongs to the integrating application.

| Schema | Dosage mapping |
| --- | --- |
| Ordered phases | sequence 1…N, contiguous and already ordered |
| source_text | First Dosage.text |
| route / body_site | route.text / site.text; no invented terminology coding |
| Fixed numeric dose | doseAndRate[0].doseQuantity |
| Dose range | doseAndRate[0].doseRange.low/high |
| dose_unit | Quantity unit and code, system `http://unitsofmeasure.org` |
| frequency | timing.repeat.frequency, period, periodUnit |
| duration_days | timing.repeat.boundsDuration in d |
| Calendar / meal/bedtime timing | timing.repeat.dayOfWeek / when |
| R4 PRN without indication | asNeededBoolean |
| R4 PRN with indication | asNeededCodeableConcept.text; Boolean omitted (choice type) |
| R5 PRN | asNeeded plus optional asNeededFor[0].text |

Safety findings are local analysis metadata and are not serialized. Re-run unit
assessment after import with `validate_instruction`; no safety status is inferred
from imported data. Phase fields and source text round-trip within the subset.

Imports reject unknown fields (including modifierExtension), unsupported coding,
multiple doseAndRate entries, conflicting choices, mixed units, quantity
comparators, unsupported timing/bounds, noncontiguous sequence, subsequent phase
text, and wrong-version PRN fields. This stricter-than-FHIR subset deliberately
rejects many valid external Dosage objects to avoid silent information loss.
No arbitrary FHIR document interoperability claim is made.
