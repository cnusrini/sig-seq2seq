# `sig-seq2seq` — Detailed Software Requirements & Architecture Specification

**Package Name:** `sig-seq2seq`  
**Repository:** `cnusrini/sig-seq2seq`  
**Version Target:** `v0.1.0` (Initial Public Release)  
**Primary Domain:** Clinical Natural Language Processing / Medication Safety / Neuro-Symbolic Verification  
**Runtime Stack:** Python 3.10–3.12, PyTorch, Hugging Face Transformers (`ByT5` / `T5`), ONNX Runtime, Pydantic v2, Pint / UCUM Rules, Typer  
**License:** Apache License 2.0 (`SPDX-License-Identifier: Apache-2.0`)  
**Repository Visibility:** **Public**

---

## 1. Project Overview & Problem Motivation

### 1.1 Executive Summary
`sig-seq2seq` is a lightweight, offline **neuro-symbolic prescription instruction (`Sig`) parser and medication safety validator** for Python. It pairs a compact byte-level sequence-to-sequence transformer (`ByT5-small`) with a deterministic **UCUM (Unified Code for Units of Measure)** dimensional validator and **HL7 FHIR R4/R5 `Dosage`** serializer—converting messy, abbreviated clinical administration instructions into validated structured JSON while flagging unit-conversion errors and dosage outliers in `< 10 ms` on a standard CPU.

### 1.2 Statement of Need
Electronic prescriptions and clinical medication lists rely on free-text administration instructions (`Sig` strings) packed with Latin shorthand, irregular spacing, spelling typos, and multi-phase dosing schedules (e.g., `"Apply thin film to affected plaques BID x 14d, then weekends only PRN flare"`, `"1-2 gtts ou qid prn itch"`, or `"Take ii tabs po q12h x 7d"`). Existing open-source approaches fail on clinical `Sig` parsing in three critical ways:
1. **Deterministic Regex & Rule Pipelines:** Break silently whenever clinicians introduce minor typos (`"appply"`, `"tbalet"`), non-standard phrasing, or multi-step taper schedules.
2. **Large Language Models (7B–70B LLMs):** Introduce prohibitive CPU latency, high infrastructure cost, non-deterministic output formatting, and hallucination risks when deployed in high-throughput pharmacy or hospital pipelines.
3. **Lack of Symbolic Dose & Unit Verification:** Neural sequence models alone treat numeric quantities (`5 mg` vs. `500 mg` or `1 mL` vs. `10 mL`) as plain text tokens without validating dimensional unit safety or maximum daily exposure limits.

`sig-seq2seq` resolves all three issues by isolating neural parsing to a tiny, typo-resilient byte-level transformer (`ByT5`) whose structured output is deterministically verified by a symbolic **UCUM dimensional & monograph dose guardrail** before emitting HL7 FHIR-compliant `Dosage` objects.

---

## 2. Engineering & Open-Source Quality Standards

To ensure high code quality, reproducibility, and effortless external adoption, the repository must enforce every standard below from `v0.1.0` onward:

* [ ] **Per-File SPDX License Headers:** Root `LICENSE` (`Apache-2.0`) plus `# SPDX-License-Identifier: Apache-2.0` at the top of **every `.py` source, benchmark, and test file**.
* [ ] **Multi-Platform Linux CI & Near-100% Coverage:** `.github/workflows/ci.yml` executes `pytest --cov=sig_seq2seq` on **Ubuntu Linux** (plus macOS/Windows matrix checks) across Python `3.10`, `3.11`, and `3.12`, enforcing **`>= 95%` test coverage**.
* [ ] **Strict Static Typing & Linting:** 100% type-annotated public API passing `mypy --strict src/sig_seq2seq`, `ruff check .`, and `ruff format --check .` with zero warnings.
* [ ] **Hosted Online Documentation Website:** Publicly hosted documentation site (`docs/` + `mkdocs.yml`) deployed via GitHub Pages covering installation, schema definitions, UCUM safety rules, benchmarks, and full API reference.
* [ ] **100% Public & Reproducible Offline Fixtures:** `data/sample/` and `benchmarks/` contain synthetic and public DailyMed-derived `Sig` fixtures so `pytest` and benchmarks execute offline in `< 5 seconds` with zero PHI or GPU requirements.
* [ ] **Clean Source Distribution Packaging:** `python -m build` produces clean `.whl` and `.tar.gz` archives stripped of `.git`, `.DS_Store`, `._*`, or temporary checkpoint artifacts.

---

## 3. Repository Directory Structure

```text
sig-seq2seq/
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   ├── bug_report.md
│   │   ├── feature_request.md
│   │   └── good_first_issue.md
│   └── workflows/
│       ├── ci.yml                    # Linux/macOS/Win matrix pytest + coverage (>=95%) + ruff + mypy
│       └── docs.yml                  # Auto-deploy MkDocs Material site to GitHub Pages
├── benchmarks/
│   ├── bench_sig_parsers.py          # Exact-match JSON, Field-F1 & CPU throughput vs. regex/LLMs
│   ├── baselines.py                  # Regex baseline & open-weight LLM comparison harness
│   ├── sig_bench_500.jsonl           # 100% public synthetic & DailyMed Sig evaluation benchmark
│   └── results_sample.json           # Recorded baseline benchmark metrics
├── data/
│   └── sample/                       # Lightweight offline fixture for unit tests (<5s)
│       └── sample_sigs.jsonl
├── docs/
│   ├── index.md                      # Hero overview, pip install & 5-line quickstart
│   ├── architecture.md               # Byte-level ByT5 seq2seq + symbolic UCUM guardrail design
│   ├── schema_reference.md           # Pydantic SigInstruction & TaperPhase field specification
│   ├── ucum_safety_rules.md          # Deterministic UCUM unit & max-daily-dose guardrail rules
│   ├── fhir_mapping.md               # Bidirectional HL7 FHIR R4/R5 Dosage serialization guide
│   ├── benchmarks.md                 # Accuracy, latency & RAM footprint comparison tables
│   └── api_reference.md              # Auto-generated mkdocstrings API reference
├── paper/
│   ├── main.tex                      # Concise LaTeX software paper (<= 4 pages + references)
│   ├── paper.md                      # Concise Markdown software overview (750–1,750 words)
│   ├── refs.bib                      # BibTeX citations (ByT5, UCUM, HL7 FHIR, Clinical NLP)
│   └── figures/
│       └── accuracy_vs_latency.png
├── src/
│   └── sig_seq2seq/
│       ├── __init__.py               # Public API exports (SigParser, SigInstruction) & __version__
│       ├── cli.py                    # Typer CLI (parse, batch, train, export-onnx, bench)
│       ├── exceptions.py             # Custom parsing, schema & UCUM validation exceptions
│       ├── export.py                 # ONNX dynamic INT8 quantization exporter for CPU inference
│       ├── fhir_export.py            # Bidirectional HL7 FHIR R4/R5 Dosage JSON serializer
│       ├── model.py                  # PyTorch / Hugging Face ByT5 seq2seq trainer & predictor
│       ├── schema.py                 # Pydantic v2 models (SigInstruction, TaperPhase, SafetyFlag)
│       ├── synthetic.py              # Reproducible Sig & Latin-shorthand data generator
│       └── ucum_validator.py         # Symbolic UCUM dimensional & daily max-dose safety checker
├── tests/
│   ├── conftest.py                   # Shared fixtures for synthetic Sigs, mock model & UCUM rules
│   ├── test_cli.py
│   ├── test_export.py
│   ├── test_fhir_export.py
│   ├── test_model.py
│   ├── test_schema.py
│   ├── test_synthetic.py
│   └── test_ucum_validator.py
├── CODE_OF_CONDUCT.md                # Contributor Covenant v2.1
├── CONTRIBUTING.md                   # Dev setup, ruff/mypy/pytest instructions & PR guide
├── LICENSE                           # Apache License 2.0
├── mkdocs.yml                        # MkDocs Material + mkdocstrings config
├── pyproject.toml                    # Hatchling build config, dependencies, Ruff & Pytest settings
├── README.md                         # Hero description, badges, quickstart & benchmark table
└── REQUIREMENTS.md                   # Detailed software requirements specification
```

---

## 4. Detailed Functional Requirements

### 4.1 Structured Schema & Synthetic Data Generator (`schema.py` & `synthetic.py`)
* **FR-01 (Typed `Sig` Data Schema — `sig_seq2seq.schema`):**
  * Define strict Pydantic v2 models (`SigInstruction` and `TaperPhase`) capturing:
    * `dose_min` / `dose_max` (`float | None`, supporting ranges like `"1-2 tablets"`).
    * `dose_unit` (`str`, normalized to UCUM codes such as `{tbl}`, `{cap}`, `mg`, `ug`, `mL`, `g`, `{drop}`, `{puff}`).
    * `route` (`str`, standardized to SNOMED CT / NCI route concepts: `oral`, `topical`, `ophthalmic`, `subcutaneous`, `inhalation`, `otic`).
    * `frequency_value` & `frequency_period` (`float`, `str` — e.g., `2` per `1 d` for `BID`, `1` per `14 d` for `q2w`).
    * `duration_days` (`float | None`), `body_site` (`str | None`), `is_prn` (`bool`), `prn_indication` (`str | None`), and ordered `taper_phases` (`list[TaperPhase]`).
* **FR-02 (Reproducible Synthetic `Sig` & Typo Generator — `sig_seq2seq.synthetic`):**
  * Generate deterministic, high-diversity training and evaluation pairs `(noisy_sig_text, ground_truth_json)` covering:
    * Latin & clinical shorthand (`qd`, `bid`, `tid`, `qid`, `qod`, `qhs`, `ac`, `pc`, `po`, `top`, `ou`, `od`, `os`, `gtts`, `ung`, `lot`, `prn`, `ud`).
    * Roman numerals and spelled-out numbers (`"i-ii tabs"`, `"two puffs"`, `"half tablet"`).
    * Multi-phase dermatology and systemic tapers (`"Apply BID x 2 weeks, then once daily x 1 week, then weekends only"`).
    * Realistic character-level typos and missing spaces (`"1tab po bid"`, `"appply thin layer"`).

### 4.2 Byte-Level Sequence-to-Sequence Neural Parser (`model.py`)
* **FR-03 (Byte-Level Transformer Fine-Tuning — `sig_seq2seq.model`):**
  * Fine-tune a compact byte-level encoder-decoder transformer (`google/byt5-small`, operating directly on UTF-8 bytes without fragile subword vocabulary splits) to emit canonical, schema-constrained JSON strings.
  * Support deterministic random seeds, gradient accumulation, and constrained JSON decoding so output strings always parse cleanly into `SigInstruction` objects.

## 6. Community Contributor To-Do Checklist (Pin as GitHub Issue #1)

* [good first issue] Specialty Shorthand & Latin Corpus (synthetic.py): Expand synthetic Sig templates with ophthalmology, otic, and dermatology Latin abbreviations (gtts, ou, od, os, aa, qs, ung, lot).
* [good first issue] Pediatric Weight-Based (mg/kg/day) UCUM Validator (ucum_validator.py): Add dimensional unit checks for weight-adjusted pediatric dosing (mg/kg/dose and mg/kg/day) given patient weight in kg.
* [enhancement] Biologic Loading & Maintenance Schedule Grammar (schema.py): Support complex subcutaneous biologic schedules (e.g., "300 mg SC at Weeks 0, 1, 2, 3, 4, then 300 mg every 4 weeks").
* [enhancement] Direct rx-arrow & derm-rx Monograph Lookup: Automatically fetch drug-specific max daily dose and topical potency duration limits when an RxCUI is passed alongside the Sig string.
* [demo] Interactive Hugging Face Space & Public Sig-Bench Leaderboard: Deploy a browser demo where users type messy Sig instructions to inspect parsed JSON, HL7 FHIR Dosage output, and UCUM safety flags.

## 7. Phased Development Milestones

1. v0.1.0 (Initial Public Release): Initialize public repository (cnusrini/sig-seq2seq) with folder layout, REQUIREMENTS.md, Apache-2.0 license (per-file SPDX headers), schema.py, synthetic.py, ucum_validator.py, fhir_export.py, pytest CI (>= 95% coverage), and MkDocs site.
2. v0.2.0 (ByT5 Fine-Tuning, ONNX Export & PyPI Release): Release fine-tuned ByT5-small weights on Hugging Face Hub, implement export.py (INT8 ONNX runtime), publish sig-seq2seq on PyPI, and record baseline accuracy vs. latency tables in benchmarks/.
3. v0.3.0 (Multi-Phase Tapers & Community Adoption): Expand multi-step taper parsing, onboard external PRs via good first issue tickets, and deploy interactive Hugging Face Space demo.
4. v1.0.0 (Archival Release & Software Manuscript): Finalize software manuscript (paper/main.tex / paper/paper.md), archive release on Zenodo with DOI, and publish reproducible benchmark artifacts.
