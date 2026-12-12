"""Entity-disjoint train/test split shared by the benchmark runner and the HF export.

Kept dependency-light (numpy + pandas only) so the export does not pull the matcher stack.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def entity_disjoint_split(df: pd.DataFrame, seed: int, test_frac: float) -> list[str]:
    """Deterministic entity-disjoint split label per pair row: ``train`` | ``test`` | ``drop``.

    Partitions canonical ENTITIES (not pair rows) so no test entity's surfaces are ever seen
    during RegressionV1 training. Positives have id1==id2 (one entity) so they stay whole;
    easy negatives whose two entities land on opposite sides are dropped; synthetic hard
    negatives (unique ids per pair) get a coin. Shared by the benchmark runner and the
    Hugging Face export so the published splits are exactly the benchmarked ones.
    """
    ent_rng = np.random.default_rng(seed)
    canonical_entity_ids = sorted(
        {i for i in pd.concat([df["id1"], df["id2"]]) if str(i).startswith("E")})
    is_test_entity = {eid: bool(ent_rng.random() < test_frac) for eid in canonical_entity_ids}
    hn_rng = np.random.default_rng(seed + 1)

    split: list[str] = []
    for a, b in zip(df["id1"], df["id2"], strict=True):
        if str(a).startswith("E") and str(b).startswith("E"):
            ta, tb = is_test_entity[a], is_test_entity[b]
            split.append(("test" if ta else "train") if ta == tb else "drop")
        else:  # synthetic hard negative
            split.append("test" if hn_rng.random() < test_frac else "train")
    return split
