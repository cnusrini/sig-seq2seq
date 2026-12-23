# SPDX-License-Identifier: Apache-2.0
"""Seeded synthetic data, with labels composed independently of the parser."""

from __future__ import annotations

import random

from sig_seq2seq.schema import SigInstruction, TaperPhase


def generate_pairs(
    count: int = 100, *, seed: int = 42, noisy: bool = True
) -> list[tuple[str, SigInstruction]]:
    """Generate reproducible examples; no patient records or external downloads.

    Finite template families are for software evaluation, not clinical accuracy.
    Labels never come from parsing the generated text. Split by template family
    for real model evaluation to avoid train/test leakage.
    """
    if count < 0:
        raise ValueError("count must be nonnegative")
    rng = random.Random(seed)
    pairs: list[tuple[str, SigInstruction]] = []
    for _ in range(count):
        family = rng.randrange(4)
        frequency, value = rng.choice([("qd", 1), ("bid", 2), ("tid", 3), ("qid", 4)])
        dose = rng.choice([1, 2, 3])
        duration = rng.choice([3, 7, 14, 21])
        numeral = rng.choice(
            [str(dose), ["i", "ii", "iii"][dose - 1], ["one", "two", "three"][dose - 1]]
        )
        data: dict[str, object] = {
            "frequency_value": value,
            "frequency_period": "1 d",
            "duration_days": duration,
        }
        if family == 0:
            text = f"Take {numeral} tabs po {frequency} x {duration}d"
            data.update(dose_min=dose, dose_max=dose, dose_unit="{tbl}", route="oral")
        elif family == 1:
            text = f"{numeral}-{dose + 1} gtts ou {frequency} x {duration}d prn itch"
            data.update(
                dose_min=dose,
                dose_max=dose + 1,
                dose_unit="{drop}",
                route="ophthalmic",
                body_site="both eyes",
                is_prn=True,
                prn_indication="itch",
            )
        elif family == 2:
            text = f"Inhale {numeral} puffs inhalation {frequency} x {duration}d"
            data.update(dose_min=dose, dose_max=dose, dose_unit="{puff}", route="inhalation")
        else:
            text = (
                f"Apply thin layer to affected plaques {frequency} x {duration}d, "
                "then once daily x 7d, then weekends only prn flare"
            )
            data.update(
                route="topical",
                body_site="affected plaques",
                taper_phases=(
                    TaperPhase(
                        route="topical",
                        body_site="affected plaques",
                        frequency_value=1,
                        frequency_period="1 d",
                        duration_days=7,
                    ),
                    TaperPhase(
                        route="topical",
                        body_site="affected plaques",
                        frequency_value=1,
                        frequency_period="1 d",
                        days_of_week=("sat", "sun"),
                        is_prn=True,
                        prn_indication="flare",
                    ),
                ),
            )
        if noisy and rng.random() < 0.5:
            text = text.replace("Apply", "appply").replace(" tabs", "tabs")
        pairs.append((text, SigInstruction.model_validate(data)))
    return pairs
