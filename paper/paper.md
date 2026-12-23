# sig-seq2seq: an offline foundation for structured prescription instructions

*Software overview draft for v0.1.0; not a submitted or peer-reviewed manuscript.*

## Motivation

Prescription administration instructions combine quantities, routes, timing,
durations, body sites, and conditional language. A single string may contain
multiple phases, such as an initial twice-daily course followed by daily use and
then weekend-only administration. Extracting these components is useful for
research on medication data quality, but producing plausible structured output
is insufficient. An incorrect number or silently discarded qualification can
change the meaning of an instruction. Software should expose uncertainty and
reject unsupported content before downstream systems interpret it as complete.

sig-seq2seq provides an offline Python foundation for this problem. The initial
release emphasizes typed representation, bounded parsing, explicit unit
conversions, and version-aware serialization. Its larger design explores a
neuro-symbolic architecture: a byte-level sequence-to-sequence model proposes a
structured interpretation, and deterministic software validates schema and unit
relationships. The initial release does not include clinically evaluated model
weights or demonstrate that this architecture improves patient outcomes. Its
contribution is a small, inspectable implementation with reproducible fixtures
and clearly separated claims about implemented software and future research.

## Design and implementation

The central representation is a Pydantic instruction containing a dose range,
unit, route, frequency, period, duration, site, conditional indication, and later
phases. Missing quantities remain unknown rather than being filled with defaults.
Phase ordering is explicit. Calendar restrictions and meal or bedtime timing are
represented separately from daily frequency, preventing weekend schedules from
being flattened into a fractional daily instruction. Invalid ranges, nonfinite
numbers, inconsistent frequency pairs, and unknown fields fail validation.

The default parser implements a conservative grammar. It recognizes a documented
subset of common shorthand, numerals, ranges, and ordered transitions. It requires
the normalized input to match completely, including supported qualifiers. Unknown
clauses raise a domain exception. This behavior makes unsupported examples visible
in batch processing instead of producing partial interpretations that look
complete. Normalization handles only documented spelling variants and selected
missing spaces. It is not a general natural-language understanding system.

The optional neural adapter loads local Hugging Face seq2seq weights and uses
CPU inference with deterministic greedy generation. ByT5 is an intended backbone
because its byte-level representation avoids a separate subword vocabulary [1].
The adapter validates generated JSON against the same schema. Schema validation
can reject malformed output but cannot establish semantic agreement with the
original text. Token-level schema-constrained decoding, robust uncertainty
estimation, and a fine-tuned clinical parser remain future work. Experimental
training and ONNX export adapters provide an integration path without making
model downloads necessary for core installation or tests.

## Unit assessment and interoperability

The unit module implements an explicit subset of UCUM relationships [2]. Mass
units convert through fixed factors; volume and count annotations retain their
own meanings. Tablets cannot become milligrams without product strength, and
milligrams cannot become milliliters without concentration. The implementation
also preserves the semantic distinction between tablets, drops, and puffs even
though annotations are formally dimensionless in UCUM algebra. It does not
claim to implement the complete UCUM expression language.

Exposure checks accept a daily limit supplied by the caller. Each phase is
examined independently using the dose range maximum and stated frequency.
Long-interval or weekend schedules are not averaged into a smaller administration-
day dose. Missing limits, incomplete quantities, incompatible units, and bilateral
site ambiguity produce explicit findings. Exceeding a supplied threshold produces
an error finding. These checks do not select a clinically appropriate threshold,
validate drug identity, infer patient weight, or certify an instruction as safe.

FHIR interoperability is implemented as a strict subset of the R4 and R5 Dosage
datatypes [3,4]. Phases map to ordered Dosage entries; quantities, ranges, timing,
route text, site text, and conditional indications have explicit mappings. R4
conditional instructions use a choice field, whereas R5 has separate boolean and
indication fields. The importer rejects unsupported fields and conflicting
choices rather than silently discarding them. It does not accept arbitrary FHIR
resources or claim conformance to every external implementation profile.

## Reproducibility and evaluation

The repository includes seeded synthetic fixtures with independently composed
labels. These examples cover four finite template families, shorthand variants,
selected spacing errors, dose ranges, and taper transitions. They contain no
patient data and no externally derived DailyMed records. The 500-row benchmark
is a software regression corpus; repeated templates and examples are possible.
It is unsuitable as evidence of performance on naturally occurring prescriptions.

The benchmark runner records exact phase match and micro-averaged nonempty field
F1. Parser failures remain in the denominator. It also records latency, throughput,
Python/platform information, and a corpus digest. A deliberately narrow regex
comparator illustrates the runner, while optional local models or saved external
model predictions can be evaluated through the same interface. Saved predictions
provide accuracy measurements only, because reading them is not inference. The
figure distributed with this draft plots the observed local synthetic run and
must not be interpreted as a clinical comparison or neural speed claim.

Tests exercise schema rejection, uncertainty handling, conversion boundaries,
peak daily exposure, taper ordering, CLI exit behavior, and FHIR round trips.
Optional integration contracts use mocks in the fast offline suite; separate
smoke checks are needed for actual training and exported graph execution. The
repository enforces linting, strict API typing, coverage, clean packaging, and a
nine-combination operating-system/Python CI matrix.

## Limitations and next steps

The rule grammar covers a bounded language and explicitly rejects many common
instructions. The current release lacks drug-specific monographs, pediatric
weight-based calculations, general biologic loading schedules, and validated
clinical performance. Future work should hold out template families, independently
annotate public examples with reviewed provenance, compare credible baselines,
and evaluate dose and timing errors separately from aggregate field scores.
Clinical deployment would require independent validation, expert review, and
workflow-specific risk assessment beyond this software release.

## References

1. Xue et al. ByT5: Towards a token-free future with pre-trained byte-to-byte models. https://aclanthology.org/2022.tacl-1.17/
2. UCUM specification. https://ucum.org/ucum
3. HL7 FHIR R4 Dosage. https://hl7.org/fhir/R4/dosage.html
4. HL7 FHIR R5 Dosage. https://hl7.org/fhir/R5/dosage.html
