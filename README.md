# sig-seq2seq

[![CI](https://github.com/cnusrini/sig-seq2seq/actions/workflows/ci.yml/badge.svg)](https://github.com/cnusrini/sig-seq2seq/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

Offline prescription instruction tooling for Python 3.10–3.12: typed schemas,
seeded synthetic examples, conservative parsing, unit checks, and FHIR Dosage mapping.

**v0.1.0 is a research/development release.** The default parser is an explicit rule
grammar, not a trained neural model. No fine-tuned weights are bundled. Optional
local ByT5 training/inference and ONNX export integrations are experimental and
require separate dependencies and weights. Schema-valid JSON is not proof that a
model extracted an instruction correctly. Do not use this package to make patient
care decisions without independent validation and clinician review.

## Install from source

```sh
git clone https://github.com/cnusrini/sig-seq2seq.git
cd sig-seq2seq
python -m pip install -e '.[dev]'
```

No PyPI publication is claimed. Core parsing and tests require no GPU, model
download, network access, or patient data after installation.

```python
from sig_seq2seq import SigParser
from sig_seq2seq.fhir_export import to_fhir

instruction = SigParser().parse("Take ii tabs po q12h x 7d")
print(instruction.model_dump_json(indent=2))
print(to_fhir(instruction, version="R5"))
```

```sh
sig-seq2seq parse '1-2 gtts ou qid prn itch' --fhir
sig-seq2seq batch instructions.txt
sig-seq2seq bench --count 500
python benchmarks/bench_sig_parsers.py
pytest
ruff check .
ruff format --check .
mypy --strict src/sig_seq2seq
python -m build
mkdocs build --strict
```

## Plain-English overview: before and after

Prescription instructions often arrive as shorthand such as `1-2 gtts ou qid prn
itch`, with dose ranges, routes, conditional use, and multiple treatment phases
packed into one line. Software consuming that text needs to preserve those details
and identify instructions it cannot interpret reliably.

`sig-seq2seq` turns supported instructions into typed fields that other applications
can inspect and serialize as FHIR Dosage data. In v0.1.0, the default parser uses an
explicit rule grammar with selected typo corrections; optional local ByT5 adapters
support future model experiments. Fine-tuned weights and a measured `<8 ms` neural
CPU result are not included in this release.

The unit checker compares compatible quantities against a caller-supplied daily
limit and reports missing context. It helps expose unit and exposure problems;
schema validation and these checks do not establish clinical safety.

## Real-world-style examples

These illustrative examples show current software behavior, not prescribing advice.

### 1. Dermatology: a multi-phase topical schedule

A clinician might type:

```text
Appply thin film to affected plaques BID x 14d, then qd x 7d, then wknds only PRN flare
```

The current grammar supports `weekends only`; `wknds only` is not yet recognized.
Using the supported spelling:

```python
from sig_seq2seq import SigParser
from sig_seq2seq.fhir_export import to_fhir

result = SigParser().parse(
    "Appply thin film to affected plaques BID x 14d, "
    "then qd x 7d, then weekends only PRN flare"
)
dosages = to_fhir(result, version="R5")
```

| Phase | Route | Timing | Duration | Conditional use |
| --- | --- | --- | --- | --- |
| 1 | topical | Twice daily | 14 days | No |
| 2 | topical | Once daily | 7 days | No |
| 3 | topical | Once on each Saturday/Sunday, when needed | Unspecified | PRN flare |

The parser corrects the supported `Appply` typo and preserves weekend days and
PRN use separately. The exporter returns three ordered Dosage entries. A thin film
has no numeric dose, so daily exposure is flagged as incomplete. Drug identity and
potency are absent: the package does not enforce a superpotent-steroid duration
limit or infer that this regimen is appropriate.

### 2. Ophthalmology: Latin shorthand and a dose range

```text
1-2 gtts ou qid prn itch
```

This supported input yields a dose range of `1–2 {drop}`, route `ophthalmic`, site
`both eyes`, frequency `4` per `1 d`, and PRN indication `itch`. The longer wording
`prn allergic itch` is outside the current bounded indication vocabulary and raises
`ParsingError`.

A consuming application could use these fields to display reviewed plain-language
instructions, preserving "as needed". Reminder scheduling and patient-facing
instruction generation are separate application responsibilities. Bilateral dosing
is flagged for an explicit per-site interpretation before total exposure assessment.

### 3. Unit checking: a volume instruction against a mass limit

```python
from sig_seq2seq import DoseLimit, SigParser

result = SigParser().parse("Take 500 mL po tid", limit=DoseLimit(1500, "mg"))
assert result.dose_unit == "mL"
assert result.frequency_value == 3
assert result.safety_flags[0].code == "INCOMPATIBLE_LIMIT"
```

The stated quantities imply `1,500 mL` per day. The supplied `mg` limit cannot be
compared with that volume without concentration information, so the checker flags
the comparison as unassessable. The example limit is synthetic. The text alone
does not identify a tablet, prove that `mL` was a typo, or establish an overdose.
With compatible units, exposure above a supplied limit yields `MAX_DAILY_EXCEEDED`.

## Connection to a dermatology EMR workflow

An integrating EMR can pass supported free-text instructions to `SigParser`, show
the extracted fields and findings for clinician review, and embed the exported
Dosage entries in `MedicationRequest.dosageInstruction`. This makes dose ranges,
timing, PRN conditions, and phase order available as structured data.

Potential downstream integrations include `derm-rx` for separately sourced potency
rules, `fhir-derm-pa` for prior-authorization inputs, and reminder applications that
preserve conditional schedules. These connectors are not bundled. Numeric daily
quantities require sufficient dose and schedule information; thin-film amounts
and bilateral dosing remain unresolved without additional context.

## Supported scope

* Dose ranges, Roman numerals i–iii, one/two/three/half, count/mass/volume units.
* Explicit routes, qd/bid/tid/qid/qod/qhs, qNh/qNd/qNw, AC/PC timing,
  duration, bounded PRN indications, eye laterality, and ordered `then` phases.
* Thin film/layer has **unknown numeric dose**. Weekends are stored as calendar
  days, not averaged into a misleading daily dose. Unknown text raises `ParsingError`.
* Only explicitly supported typos (`appply`, `tbalet`) are normalized. Ambiguous
  `od` means right eye only in the route position. No general typo resilience is claimed.
* UCUM subset: ug, mg, g, mL and semantically distinct tablet/capsule/drop/puff
  annotations. No full UCUM grammar, density inference, pediatric calculations,
  tablet strength inference, drug lookup, or clinical monographs are bundled.
* Caller-supplied `DoseLimit` is checked against each phase's upper daily exposure.
  Absence of a flag does not establish safety. Missing limits/context are flagged.
* FHIR export emits a list of Dosage **datatypes**, not a resource or Bundle. Import
  accepts a strict documented subset, rejecting unsupported fields and choices.

```python
from sig_seq2seq import DoseLimit, SigParser

result = SigParser().parse("Take 500 mg po q6h", limit=DoseLimit(1500, "mg"))
assert result.safety_flags[0].code == "MAX_DAILY_EXCEEDED"
```

The limit above is a synthetic software example, not a medication recommendation.

## Recorded template benchmark

| Backend | Exact phase match | Field F1 | Errors / 500 | Median ms |
| --- | ---: | ---: | ---: | ---: |
| rules | 100.0% | 1.000 | 0 | 0.01942 |
| regex_baseline | 3.4% | 0.045 | 483 | 0.00046 |

These are synthetic template results on the recorded macOS/ARM environment.
Latency includes rejected inputs; the narrow baseline rejects most examples.

## Roadmap and evidence

[REQUIREMENTS.md](REQUIREMENTS.md) records the supplied design goals; it is not a
statement of completed capabilities. [docs/architecture.md](docs/architecture.md)
tracks implemented and deferred requirements. The `<10 ms` neural CPU target has
not been established. Synthetic template results are software regression evidence,
not clinical accuracy or comparison with LLMs. See [benchmarks](docs/benchmarks.md).

Read the [online documentation](https://cnusrini.github.io/sig-seq2seq/).
Documentation source lives in `docs/`. The Pages workflow deploys when GitHub Pages
is configured to use GitHub Actions. Training, export, hosted demos, Hub weights,
PyPI publication, manuscript submission, and archival DOI need separate validation
and release work; none is implied by this source release.

Contributions: [CONTRIBUTING.md](CONTRIBUTING.md). License: [Apache-2.0](LICENSE).

## Security

See [SECURITY.md](SECURITY.md) for how to report a vulnerability.
