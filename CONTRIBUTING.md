# Contributing

## Branch workflow

Develop on a feature branch (initially `feature/development`), validate the change,
then merge the feature branch into `dev`. Use `dev` as the integration branch.
Do not develop directly on `dev` or `main`. The repository owner reviews and
merges `dev` into `main`; contributors and agents must leave that merge to the
owner unless explicitly instructed otherwise.

## Development checks

Use Python 3.10–3.12 and a virtual environment. Install with
`python -m pip install -e '.[dev]'`. Run `pytest`, `ruff check .`,
`ruff format --check .`, `mypy --strict src/sig_seq2seq`, `python -m build`,
and `mkdocs build --strict` before submitting a pull request.

Every Python source, benchmark, and test file starts with
`# SPDX-License-Identifier: Apache-2.0`. Add types to public APIs. Keep runtime
imports of torch/transformers/onnx optional. Tests and core benchmarks run offline
without model weights. CI enforces combined statement/branch coverage of at least
95% on nine OS/Python combinations.

Use synthetic examples with independently authored labels. Never submit patient
records or identifiable information. Document dataset provenance, licenses, seed,
template families, and train/evaluation separation. Do not generate test labels by
running the parser being evaluated. Never invent accuracy or latency results.

For grammar changes, include success, rejection, and uncertainty tests. Avoid
silent defaults for dose, route, frequency, strength, or patient context. A new
FHIR import mapping must reject content it cannot preserve. Use primary standards
and distinguish local annotations from terminology concepts.

The contribution checklist in REQUIREMENTS.md is the roadmap. Clinical limits,
weight-based dosing, drug lookup, and biologic schedules need separate design and
validation. Small documentation, fixture, and grammar contributions are welcome.

Open a pull request describing the concrete behavior change, acceptance tests,
and any remaining unsupported inputs. Contributions are licensed Apache-2.0.

## Security

See [SECURITY.md](SECURITY.md) for how to report a vulnerability.
