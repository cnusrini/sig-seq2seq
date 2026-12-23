# SPDX-License-Identifier: Apache-2.0
"""Optional real-stack smoke test using tiny random local weights, with no downloads.

Run after installing .[neural,onnx]. This checks API wiring and graph execution,
not model quality. Temporary weights are removed automatically.
"""

from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import onnxruntime as ort
from transformers import ByT5Tokenizer, T5Config, T5ForConditionalGeneration

from sig_seq2seq.export import export_onnx
from sig_seq2seq.model import LocalByT5, train


def main() -> None:
    """Train one tiny step, generate, export, and compare encoder FP32/INT8 output."""
    with TemporaryDirectory(prefix="sig-seq2seq-smoke-") as directory:
        root = Path(directory)
        base = root / "base"
        tokenizer = ByT5Tokenizer(extra_ids=0)
        tokenizer.save_pretrained(base)
        config = T5Config(
            vocab_size=len(tokenizer),
            d_model=16,
            d_ff=32,
            d_kv=8,
            num_heads=2,
            num_layers=1,
            num_decoder_layers=1,
            decoder_start_token_id=0,
            eos_token_id=1,
            pad_token_id=0,
        )
        T5ForConditionalGeneration(config).save_pretrained(base)
        trained = root / "trained"
        train(base, [("1 mg po qd", "{}")], trained, seed=7)
        generated = LocalByT5(trained, max_new_tokens=8)("1 mg po qd")
        assert isinstance(generated, str)
        graphs = export_onnx(trained, root / "onnx")
        assert graphs
        for graph in graphs:
            ort.InferenceSession(str(graph), providers=["CPUExecutionProvider"])
        original = ort.InferenceSession(
            str(root / "onnx/encoder_model.onnx"), providers=["CPUExecutionProvider"]
        )
        quantized = ort.InferenceSession(
            str(root / "onnx/encoder_model.int8.onnx"), providers=["CPUExecutionProvider"]
        )
        inputs = tokenizer("1 mg po qd", return_tensors="np")
        feed = {
            item.name: np.asarray(inputs[item.name], dtype=np.int64)
            for item in original.get_inputs()
        }
        reference = original.run(None, feed)[0]
        actual = quantized.run(None, feed)[0]
        np.testing.assert_allclose(actual, reference, atol=0.2, rtol=0.2)
        print("PASS: local training, generation, ONNX graph loading and tiny encoder INT8 parity")


if __name__ == "__main__":
    main()
