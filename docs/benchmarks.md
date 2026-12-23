# Benchmarks and fixture provenance

`benchmarks/sig_bench_500.jsonl` has 500 synthetic rows composed from four template
families with seed 2026. `data/sample/sample_sigs.jsonl` has 24 rows with seed 43.
Labels are independently composed from parameters in `synthetic.py`, never derived
from the parser. No patient data or DailyMed content is included. Rows may repeat;
the corpus is not a unique clinical sample or a held-out natural-language dataset.

```sh
python benchmarks/bench_sig_parsers.py
sig-seq2seq bench --count 500
```

| Backend | Exact phase match | Field F1 | Errors / 500 | Median ms |
| --- | ---: | ---: | ---: | ---: |
| rules | 100.0% | 1.000 | 0 | 0.01942 |
| regex_baseline | 3.4% | 0.045 | 483 | 0.00046 |

These are synthetic template results on the recorded macOS/ARM environment.
Latency includes rejected inputs; the narrow baseline rejects most examples.

`results_sample.json` records an actual local run, environment, corpus SHA-256,
exact phase match, nonempty field micro-F1, errors, median/p95 latency, and serial
throughput. Timings exclude imports, fixture loading, and model initialization.
They include parsing, schema validation, and assessment for the rules backend.
No claim is made for the ByT5 `<10 ms` target, peak RAM, clinical accuracy, or LLM
performance. The tiny regex comparator has a deliberately narrower grammar and is
not representative of all rule-based systems. Template exact match favors the
implemented grammar and should not be interpreted as generalization evidence.

Micro-F1 compares `(phase index, field name, serialized field value)` triples for
nonempty clinical fields. Nulls, empty lists, false PRN, source text, and safety
flags are excluded. Wrong values create both a false positive and a false negative;
parser errors create misses for all reference fields. Exact match compares all
phase fields, including nulls. This is not token-level F1 or a clinical safety
metric. Every benchmark row remains in the denominator.

For a local fine-tuned model use `--model ./weights`. For previously generated LLM
outputs use `--predictions predictions.jsonl` with `text`/`instruction` rows; saved
outputs report accuracy only and no inference timing. Report model revision,
prompt, settings, hardware, leakage controls, and provenance with external runs.
Malformed predictions count as errors. No LLM weights or invented comparator
metrics are shipped. Use `.[plot]` and `python benchmarks/plot_results.py` to redraw
the observed accuracy/latency figure for the draft paper.
