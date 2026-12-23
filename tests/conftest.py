# SPDX-License-Identifier: Apache-2.0
"""Shared representative instructions."""

import pytest

from sig_seq2seq import SigParser
from sig_seq2seq.schema import SigInstruction


@pytest.fixture
def instruction() -> SigInstruction:
    return SigParser().parse("1-2 gtts ou qid x 7d prn itch")
