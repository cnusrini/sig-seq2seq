# sig-seq2seq

Offline schemas, conservative Sig parsing, synthetic fixtures, unit checks, and
FHIR Dosage mapping. Python 3.10–3.12. Apache-2.0.

Install from a clone using `python -m pip install -e .`. The package has not been
published to PyPI. Development tools: `python -m pip install -e '.[dev]'`.

```python
from sig_seq2seq import SigParser
from sig_seq2seq.fhir_export import to_fhir

result = SigParser().parse("Take ii tabs po q12h x 7d")
print(result.model_dump_json(indent=2))
print(to_fhir(result, version="R5"))
```

```sh
sig-seq2seq parse '1-2 gtts ou qid prn itch'
sig-seq2seq batch instructions.txt
sig-seq2seq bench --count 500
```

The default parser is a bounded rule grammar. Unknown text raises `ParsingError`;
it does not guess. No fine-tuned weights or clinical monographs are shipped. This
research release is not validated for patient care. Clinical review and independent
validation are required before clinical deployment. Read the supported scope and
uncertainty behavior before interpreting any structured result.
