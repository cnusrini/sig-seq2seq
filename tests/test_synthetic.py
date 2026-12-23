# SPDX-License-Identifier: Apache-2.0
"""Independent generator labels are a regression oracle, not accuracy evidence."""

import json
from pathlib import Path

import pytest

from sig_seq2seq import SigParser
from sig_seq2seq.schema import SigInstruction
from sig_seq2seq.synthetic import generate_pairs


@pytest.mark.parametrize("noisy", [True, False])
def test_generator_labels(noisy):
    pairs = generate_pairs(500, seed=123, noisy=noisy)
    assert pairs == generate_pairs(500, seed=123, noisy=noisy)
    assert pairs != generate_pairs(500, seed=124, noisy=noisy)
    assert len({text for text, _ in pairs}) > 200
    for text, expected in pairs:
        result = SigParser().parse(text)
        assert result.phases() == expected.phases()
    assert generate_pairs(0) == []
    with pytest.raises(ValueError):
        generate_pairs(-1)


def test_committed_fixtures():
    root = Path(__file__).resolve().parents[1]
    for relative, size in [
        ("data/sample/sample_sigs.jsonl", 24),
        ("benchmarks/sig_bench_500.jsonl", 500),
    ]:
        rows = [json.loads(line) for line in (root / relative).read_text().splitlines()]
        assert len(rows) == size
        for row in rows:
            assert row["provenance"] == "synthetic"
            expected = SigInstruction.model_validate(row["instruction"])
            assert SigParser().parse(row["text"]).phases() == expected.phases()
