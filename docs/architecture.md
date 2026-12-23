# Architecture and implementation status

UTF-8 text → explicit rule grammar or opt-in local seq2seq predictor → Pydantic
schema → deterministic exposure checks → JSON / FHIR Dosage datatypes.

The core installation imports no ML frameworks and makes no network requests.
`SigParser` defaults to rules. Its grammar requires all normalized input to match;
unknown clauses are rejected. Taper dose, route, and site inherit from the prior
phase only when omitted. Frequency, duration, PRN, and timing qualifiers do not
inherit. The top-level fields represent phase 1; `taper_phases` contains later
phases, avoiding duplicate representation of the first phase.

| Requirement / milestone | v0.1.0 status |
| --- | --- |
| FR-01 typed schema | Implemented with explicit unknown values; integer frequency as required by FHIR |
| FR-02 synthetic fixtures | Seeded independent template labels, ranges, numerals, tapers, selected typos |
| Specialty Latin corpus | Partial; `ung`, `lot`, `aa`, `qs`, `ud` remain unsupported and rejected |
| UCUM and max daily limit checks | Explicit subset and caller-supplied limits; no bundled drug monographs |
| R4/R5 FHIR mapping | Strict subset with version-specific PRN fields |
| Neural training/inference | Experimental local CPU adapters, optional dependencies |
| Schema-constrained token decoding | Deferred; malformed output raises `ParsingError` |
| Fine-tuned ByT5 weights / clinical evaluation | Deferred to v0.2.0 |
| INT8 ONNX | Experimental export integration; no established clinical parity or latency |
| CI / docs / packaging | Included; hosted deployment requires GitHub Pages Actions configuration |
| DailyMed fixtures | Not included; all committed examples are synthetic |
| Paper / figure | Software overview draft and observed template benchmark figure, no submission claim |

## Optional local model integration

[ByT5](https://huggingface.co/docs/transformers/model_doc/byt5) is a byte-level
encoder-decoder model. Install `.[neural]` separately, obtain and validate local
fine-tuned weights, then pass `LocalByT5(Path("weights"))` into `SigParser`.
The adapter uses local files only, CPU inference mode, greedy decoding, and schema
validation. It does not download models, promise valid JSON generation, or prove
faithfulness to the input. Random seeds support repeatability within an environment;
bit-identical training across platforms is not promised.

```sh
sig-seq2seq train ./base-weights data/sample/sample_sigs.jsonl ./checkpoints/run --seed 42 --epochs 1 --accumulation 4
sig-seq2seq export-onnx ./checkpoints/run ./onnx-output
```

Training uses supplied JSONL `text`/`instruction` pairs, gradient accumulation,
and Hugging Face Seq2SeqTrainer. Optional ONNX export uses local Optimum graphs
and ONNX Runtime dynamic QInt8 weights. Install `.[neural,onnx]`; outputs must go
to an empty directory. Test graph parity, decoder behavior and latency on a held-out
corpus before relying on exported models. Core tests exercise adapter contracts
with mocks; these are not evidence of model accuracy.

Do not split nearly identical generated examples at random for a neural accuracy
claim. Hold out template families, lexical patterns, and independently sourced
evaluation examples. The supplied 500-row corpus is a regression fixture only.

## Optional stack verification

`python benchmarks/smoke_neural.py` builds a tiny random local T5 with a ByT5
tokenizer, trains one step, generates text, exports/quantizes graphs, loads them
with ONNX Runtime, and compares encoder FP32/INT8 outputs. It downloads no weights.
This smoke check passed locally with PyTorch 2.8.0, Transformers 4.53.3 and
ONNX Runtime 1.32.0. It establishes integration wiring for that tiny model only,
not full-size ByT5 parity, decoder sequence parity, clinical validity, or CPU speed.
The legacy Optimum exporter requires the bounded PyTorch range in the extras.
