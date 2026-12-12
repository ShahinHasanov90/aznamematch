---
license: mit
language:
  - az
  - ru
  - en
pretty_name: AzNameMatch
size_categories:
  - 1K<n<10K
  - 10K<n<100K
task_categories:
  - text-classification
task_ids:
  - semantic-similarity-classification
tags:
  - entity-resolution
  - name-matching
  - transliteration
  - cross-script
  - azerbaijani
  - aml
  - sanctions-screening
  - homoglyphs
  - synthetic
  - benchmark
configs:
  - config_name: pairs
    default: true
    data_files:
      - split: train
        path: pairs/train.parquet
      - split: test
        path: pairs/test.parquet
  - config_name: pairs_full
    data_files:
      - split: all
        path: pairs_full/all.parquet
  - config_name: surfaces
    data_files:
      - split: all
        path: surfaces/all.parquet
  - config_name: homoglyph_v1
    data_files:
      - split: test
        path: homoglyph_v1/test.parquet
---

# AzNameMatch v1.0

A synthetic, reproducible benchmark for **cross-script personal- and organization-name
matching** across **Azerbaijani (Latin) ↔ Russian (Cyrillic) ↔ English/Latin
transliteration**, built for fraud / AML / sanctions-screening evaluation.

- **Code, generator, matchers, eval harness:** https://github.com/ShahinHasanov90/aznamematch
- **Technical report:** [`docs/REPORT.md`](https://github.com/ShahinHasanov90/aznamematch/blob/main/docs/REPORT.md)

Existing synthetic entity-resolution generators (FEBRL → GeCo → pseudopeople) corrupt names
*within one script*. They do not model cross-script transliteration variance, which is the
dominant divergence for post-Soviet names (`Əliyev` / `Алиев` / `Aliyev` / `Aliev`).
AzNameMatch adds a standard-grounded cross-script dimension and an adversarial homoglyph
layer for the AZ↔RU↔EN triple.

## Task

Binary pair classification: given two name strings, predict whether they refer to the
**same entity** (`label = 1`) or **different entities** (`label = 0`). Matchers output a
score in `[0, 1]`; the reference harness reports F1/P/R at best-F1 and at a fixed 0.5
operating point, PR-AUC and ROC-AUC, plus per-script-cell, robustness, fairness and
expected-cost views.

## Configs

| config | split(s) | contents |
|---|---|---|
| `pairs` (default) | `train`, `test` | the exact entity-disjoint split used for every reported number |
| `pairs_full` | `all` | every labeled pair, with a `benchmark_split` column (`train` / `test` / `drop`) |
| `surfaces` | `all` | every generated surface form with full provenance |
| `homoglyph_v1` | `test` | frozen adversarial Latin→Cyrillic confusable twins (separate threat model) |

```python
from datasets import load_dataset

pairs = load_dataset("Shahin90/aznamematch", "pairs")
test = pairs["test"]
homoglyphs = load_dataset("Shahin90/aznamematch", "homoglyph_v1", split="test")
```

## Dataset statistics

Seed `20260618`, `test_fraction = 0.6`. All counts are produced by `scripts/export_hf.py`
(see `stats.json` in this repo for row counts, label balance and SHA-256 of every file).

| | rows |
|---|---|
| canonical identities | 500 |
| labeled pairs (all) | 2993 |
| `pairs` / train | 1046 |
| `pairs` / test | 1592 |
| dropped (easy negatives straddling the entity split) | 355 |
| surfaces | 18336 |
| homoglyph_v1 | 150 |

Label balance is 1499 positive / 1494 negative over all pairs. The split drops only easy
negatives, so it shifts the balance: train has 612 positive / 434 negative, test has
887 positive / 705 negative.

## Construction

1. **Canonical identities** (500; 15% organizations) are composed combinatorially from
   **invented** component banks: AZ given names, family-name roots + era/style suffixes
   (`-ov/-ova`, `-li/-lı`, `-zadə`, `-soy`, `-oğlu`), patronymics, organization tokens.
2. **Post-Soviet suffix transitions** render the same root under alternative styles
   (`Əli → Əlizadə / Əliyev / Алиев`; `X oğlu ↔ Xovich`). This is a documented modeling
   assumption, not a claim about any real person.
3. **Cross-script transliteration** by cited standards: AZ Latin↔Cyrillic (BGN/PCGN, ALA-LC,
   ISO 9), RU Cyrillic→Latin (ICAO Doc 9303, GOST 7.79, BGN/PCGN, ALA-LC), plus capped ad-hoc
   standardless variants.
4. **Intra-script corruption** in the FEBRL/GeCo paradigm: character edits, OCR and phonetic
   confusions, AZ keyboard-adjacency typos, diacritic loss (`ə→e`, `ş→s`, …), abbreviation,
   token reorder, patronymic drop, case and punctuation noise.
5. **Labeled pairs:** positives are stratified across script-pair cells (AZ-RU / AZ-EN /
   RU-EN / same); 50% of negatives are **hard** (`token_swap`, `generation_collision`,
   `surname_collision`, `one_edit`). Exact duplicates are removed.
6. **Adversarial homoglyphs** (`homoglyph_v1`): Latin characters swapped for Unicode TR39
   Cyrillic confusables on a subset of identities, versioned separately from the core set.

Every surface and pair carries provenance (`script`, `translit_standard`, `corruption_types`,
`suffix_transform`, `name_origin_group`, `hardness`, `hard_negative_type`), which enables
error decomposition and fairness slicing.

## Split: entity-disjoint

The split partitions **canonical entities**, not pair rows, so no test entity's surfaces are
seen in training. Positives (one entity) stay whole; easy negatives whose two entities fall
on opposite sides are dropped (`benchmark_split = drop` in `pairs_full`); synthetic hard
negatives (unique ids) are assigned by a seeded coin. The split function is shared by the
benchmark runner and the export, and the export fails if its counts differ from the
committed reference run.

## Fields

`pairs`: `pair_id`, `id1`, `id2`, `surface1`, `surface2`, `label`, `script_pair`
(`AZ-RU` | `AZ-EN` | `RU-EN` | `same`; AZ = `latn-az`, RU = `cyrl`, EN = `latn-translit`),
`hardness`, `hard_negative_type`, `scripts`, `standards`, `corruption_types`,
`suffix_transforms`, `name_origin_groups`, `is_homoglyph`.

`surfaces`: `canonical_id`, `entity_type`, `surface`, `script`, `translit_standard`,
`corruption_types`, `suffix_transform`, `name_origin_group`, `given`, `patronymic`, `family`,
`org_tokens`, `is_homoglyph`, `homoglyph_codepoints`.

`homoglyph_v1`: `canonical_id`, `clean`, `attacked`, `label`, `is_homoglyph`,
`swapped_codepoints`, `diacritics_stripped`, `fold_clean`, `fold_attacked`.

Full schema: [`docs/dataset_schema.md`](https://github.com/ShahinHasanov90/aznamematch/blob/main/docs/dataset_schema.md).

## Reference results (test split, 1592 pairs)

From the committed run in the GitHub repo; reproduce with `scripts/reproduce.sh`.

| matcher | F1 | P | R | PR-AUC | ROC-AUC |
|---|---|---|---|---|---|
| regression_v1 | 0.860 | 0.884 | 0.838 | 0.951 | 0.928 |
| phonetic (normalized) | 0.754 | 0.667 | 0.866 | 0.607 | 0.612 |
| hybrid_blend | 0.727 | 0.573 | 0.993 | 0.494 | 0.463 |
| hybrid_cascade | 0.727 | 0.573 | 0.993 | 0.488 | 0.436 |
| semantic (multilingual MiniLM cosine) | 0.720 | 0.565 | 0.990 | 0.481 | 0.422 |
| lexical (token-set) | 0.719 | 0.569 | 0.976 | 0.437 | 0.323 |
| lexical (Jaro-Winkler) | 0.716 | 0.562 | 0.987 | 0.558 | 0.406 |
| phonetic (vanilla) | 0.716 | 0.557 | 1.000 | 0.492 | 0.362 |

`regression_v1` replicates the name-centric feature subset of OpenSanctions nomenklatura
RegressionV1 and is trained on the `train` split only.

## Provenance and privacy

- **100% synthetic.** Component banks are invented, plausible AZ/RU forms; they are not
  copied from any registry, customs or government data, sanctions list or public-figure list.
- A denylist of well-known real full names blocks accidental reproduction of public figures.
  It is a guard, not a guarantee: with common AZ given names and surname roots, a generated
  full name can coincide with a real person's name by chance. No record describes any real
  person.
- Synthetic date-of-birth and ID-number fields used inside the generator are **not**
  included in this release.

## Limitations

- **Synthetic distribution ≠ real name frequency.** Script-pair cell proportions are
  engineered for stable per-cell metrics, not estimates of real-world prevalence.
- **Rule-based transliteration** is one of several valid renderings per standard edition.
- **Suffix-transition positives** (e.g. `Əliyev ↔ Əlizadə`) are a stated modeling assumption.
- **The homoglyph set is a capability check**, not graded difficulty.
- Results are an upper-bound proxy on this controlled distribution, not a production
  guarantee for real screening traffic.

## License

MIT (code and data), same as the GitHub repository.

## Citation

```bibtex
@misc{hasanov2026aznamematch,
  title        = {AzNameMatch: A Reproducible Benchmark for Cross-Script Azerbaijani--Russian--English Name Matching},
  author       = {Hasanov, Shahin},
  year         = {2026},
  howpublished = {\url{https://github.com/ShahinHasanov90/aznamematch}},
  note         = {Dataset: \url{https://huggingface.co/datasets/Shahin90/aznamematch}}
}
```
