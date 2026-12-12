import pandas as pd

from aznamematch.eval.split import entity_disjoint_split


def _df() -> pd.DataFrame:
    rows = []
    for i in range(40):
        e = f"E{i:06d}"
        rows.append((e, e))  # positive: one entity
        rows.append((e, f"E{(i + 1) % 40:06d}"))  # easy negative: two entities
        rows.append((f"HX{i:05d}a", f"HX{i:05d}b"))  # synthetic hard negative
    return pd.DataFrame(rows, columns=["id1", "id2"])


def test_split_is_deterministic():
    df = _df()
    assert entity_disjoint_split(df, 7, 0.6) == entity_disjoint_split(df, 7, 0.6)


def test_split_is_entity_disjoint():
    df = _df().assign(split=entity_disjoint_split(_df(), 7, 0.6))
    canon = df[df["id1"].str.startswith("E") & df["id2"].str.startswith("E")]
    train_ents = set(canon[canon["split"] == "train"][["id1", "id2"]].to_numpy().ravel())
    test_ents = set(canon[canon["split"] == "test"][["id1", "id2"]].to_numpy().ravel())
    assert not train_ents & test_ents
    assert (canon[canon["id1"] == canon["id2"]]["split"] != "drop").all()
    hard = df[~df["id1"].str.startswith("E")]
    assert set(hard["split"]) <= {"train", "test"}
