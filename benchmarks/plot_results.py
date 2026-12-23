# SPDX-License-Identifier: Apache-2.0
"""Render only observed results; run with the plot extra installed."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

root = Path(__file__).resolve().parents[1]
report = json.loads((root / "benchmarks/results_sample.json").read_text())
fig, axis = plt.subplots(figsize=(7, 4))
for name, values in report["results"].items():
    if values["median_ms"] is not None:
        axis.scatter(values["median_ms"], values["exact_match"] * 100, s=65)
        axis.annotate(
            name,
            (values["median_ms"], values["exact_match"] * 100),
            xytext=(8, -10),
            textcoords="offset points",
        )
axis.set(
    xlabel="Median parsing latency (ms)",
    ylabel="Exact phase match (%)",
    ylim=(-8, 108),
    title="Synthetic templates: software regression only",
)
axis.margins(x=0.5)
axis.set_xlim(left=0)
axis.grid(alpha=0.2)
fig.tight_layout()
fig.savefig(root / "paper/figures/accuracy_vs_latency.png", dpi=180)
