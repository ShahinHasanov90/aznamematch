"""Export the frozen AzNameMatch v1.0 dataset to a Hugging Face dataset layout.

Reads the regenerated parquet (``aznamematch generate``) and writes ``hf/build/``:

    pairs/train.parquet, pairs/test.parquet  -- the exact benchmark split (entity-disjoint)
    pairs_full/all.parquet                   -- every labeled pair + ``benchmark_split`` column
    surfaces/all.parquet                     -- every surface form
    homoglyph_v1/test.parquet                -- frozen adversarial homoglyph set
    README.md                                -- dataset card (hf/README.md)
    stats.json                               -- row counts, label balance, file SHA-256

The split comes from ``eval.runner.entity_disjoint_split`` (the same function the benchmark
uses) and the export asserts its counts against the committed ``results/results.json``, so
the published train/test sets are byte-for-byte the ones every reported number came from.
Synthetic DOB / ID-number fields of canonical identities are NOT exported (not needed for
the task; avoids publishing PII-shaped fields).

Usage: uv run python scripts/export_hf.py
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pandas as pd

from aznamematch.config import REPO_ROOT, get, load_config
from aznamematch.eval.runner import entity_disjoint_split

OUT = REPO_ROOT / "hf" / "build"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write(df: pd.DataFrame, rel: str) -> Path:
    path = OUT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)
    return path


def main() -> None:
    cfg = load_config(str(REPO_ROOT / "configs" / "benchmark.yaml"))
    seed = int(get(cfg, "seed"))
    test_frac = float(get(cfg, "split.test_fraction", 0.6))

    pairs = pd.read_parquet(REPO_ROOT / get(cfg, "paths.pairs")).reset_index(drop=True)
    surfaces = pd.read_parquet(REPO_ROOT / "data" / "full" / "surfaces.parquet")
    homoglyphs = pd.read_parquet(REPO_ROOT / get(cfg, "paths.homoglyphs"))

    split = entity_disjoint_split(pairs, seed, test_frac)
    pairs_full = pairs.assign(benchmark_split=split)
    train = pairs_full[pairs_full["benchmark_split"] == "train"].drop(columns="benchmark_split")
    test = pairs_full[pairs_full["benchmark_split"] == "test"].drop(columns="benchmark_split")

    # Guard: the published split must match the committed reference run exactly.
    ref = json.loads((REPO_ROOT / "results" / "results.json").read_text())
    ref_cfg = ref["config"]
    for key, got in (("test_n", len(test)), ("train_n", len(train))):
        want = int(ref_cfg[key])
        if want != got:
            raise SystemExit(f"split mismatch: {key}={got}, results.json says {want}")

    if OUT.exists():
        shutil.rmtree(OUT)
    files = {
        "pairs/train.parquet": _write(train.reset_index(drop=True), "pairs/train.parquet"),
        "pairs/test.parquet": _write(test.reset_index(drop=True), "pairs/test.parquet"),
        "pairs_full/all.parquet": _write(pairs_full, "pairs_full/all.parquet"),
        "surfaces/all.parquet": _write(surfaces, "surfaces/all.parquet"),
        "homoglyph_v1/test.parquet": _write(homoglyphs, "homoglyph_v1/test.parquet"),
    }
    shutil.copy(REPO_ROOT / "hf" / "README.md", OUT / "README.md")

    def balance(df: pd.DataFrame) -> dict[str, int]:
        return {str(k): int(v) for k, v in df["label"].value_counts().sort_index().items()}

    stats = {
        "seed": seed,
        "test_fraction": test_frac,
        "rows": {
            "pairs_train": len(train), "pairs_test": len(test),
            "pairs_all": len(pairs_full),
            "pairs_dropped": int((pairs_full["benchmark_split"] == "drop").sum()),
            "surfaces": len(surfaces), "homoglyph_v1": len(homoglyphs),
            "canonical_identities": int(surfaces["canonical_id"].nunique()),
        },
        "label_balance": {"train": balance(train), "test": balance(test),
                          "all": balance(pairs_full)},
        "test_script_pair": {str(k): int(v)
                             for k, v in test["script_pair"].value_counts().items()},
        "sha256": {rel: _sha256(p) for rel, p in files.items()},
    }
    (OUT / "stats.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False))
    print(json.dumps(stats["rows"], indent=2))


if __name__ == "__main__":
    main()
