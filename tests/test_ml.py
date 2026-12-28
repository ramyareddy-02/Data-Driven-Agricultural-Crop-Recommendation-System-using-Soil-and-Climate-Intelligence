import shutil

import numpy as np
import pytest
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score

from ml.common import ARTIFACTS, DATASET, FEATURES, REPORTS, SEED, load_dataset, read_json, sha256, split
from ml.predict import ArtifactError, OutOfDomainError, Recommender
from ml.train import select


def test_dataset_schema_and_counts():
    df = load_dataset()
    assert list(df.columns) == [*FEATURES, "label"]
    assert len(df) == 2200 and df["label"].nunique() == 22
    assert (df["label"].value_counts() == 100).all()


def test_dataset_loader_rejects_reordered_columns(tmp_path):
    df = load_dataset()
    df[["P", "N", *FEATURES[2:], "label"]].to_csv(tmp_path / "bad.csv", index=False)
    with pytest.raises(ValueError, match="Unexpected columns"):
        load_dataset(tmp_path / "bad.csv")


def test_split_is_disjoint_stratified_and_deterministic():
    df = load_dataset()
    x_train, x_test, _, y_test = split(df)
    assert not set(x_train.index) & set(x_test.index)
    assert len(x_train) + len(x_test) == len(df)
    assert (y_test.value_counts() == 20).all()
    assert split(df)[1].index.equals(x_test.index)


def test_artifact_matches_card_and_dataset(recommender):
    card = recommender.card
    assert card["artifact_sha256"] == sha256(ARTIFACTS / "model.joblib")
    assert card["dataset"]["sha256"] == sha256(DATASET)
    assert card["feature_order"] == FEATURES and len(card["classes"]) == 22


def test_model_never_saw_test_rows(recommender):
    """The stored training matrix is exactly the training partition."""
    x_train = split(load_dataset())[0]
    restored = recommender.train_z * recommender.std + recommender.mean
    np.testing.assert_allclose(restored, x_train.to_numpy())


def test_training_is_reproducible(recommender):
    """Refitting with the recorded parameters gives the shipped model's probabilities."""
    x_train, x_test, y_train, _ = split(load_dataset())
    assert recommender.card["algorithm"] == "Random Forest"
    again = RandomForestClassifier(random_state=SEED, **recommender.card["parameters"]).fit(x_train, y_train)
    np.testing.assert_allclose(again.predict_proba(x_test), recommender.model.predict_proba(x_test), atol=1e-9)


def test_reported_accuracy_is_the_real_accuracy(recommender):
    _, x_test, _, y_test = split(load_dataset())
    metrics = read_json(REPORTS / "metrics.json")
    actual = accuracy_score(y_test, recommender.model.predict(x_test))
    assert metrics["models"][metrics["selected"]]["test"]["accuracy"] == pytest.approx(actual)
    assert set(metrics["models"]) == {"Dummy baseline", "Decision Tree", "Random Forest", "SVM"}


def test_selection_rule_prefers_low_log_loss_within_one_standard_error():
    def cv(f1, loss):
        return {"f1_macro": {"mean": f1, "std": 0.02}, "log_loss": {"mean": loss}}

    winner, shortlist, _ = select({"a": cv(0.990, 0.5), "b": cv(0.985, 0.1), "c": cv(0.900, 0.01)})
    assert winner == "b" and shortlist == ["a", "b"]


def test_three_ranked_candidates_for_many_valid_inputs(recommender):
    for _, row in load_dataset()[FEATURES].sample(25, random_state=1).iterrows():
        out = recommender.recommend(row.to_dict())["candidates"]
        p = [c["probability"] for c in out]
        assert len({c["crop"] for c in out}) == 3
        assert [c["rank"] for c in out] == [1, 2, 3]
        assert p == sorted(p, reverse=True) and 0 <= min(p) and sum(p) <= 1 + 1e-9


def test_probability_ties_go_to_the_most_similar_crop(recommender):
    """A certain cotton input leaves every other crop at 0; the runners-up must not be alphabetical."""
    row = {"N": 118, "P": 45, "K": 20, "temperature": 25, "humidity": 80, "ph": 7, "rainfall": 80}
    out = recommender.recommend(row)["candidates"]
    assert out[0]["crop"] == "cotton"
    assert [c["crop"] for c in out[1:]] != ["apple", "banana"]
    assert all(c["weak"] for c in out[1:])


def test_recommendation_is_deterministic(recommender, rice):
    assert recommender.recommend(rice) == recommender.recommend(rice)


def test_out_of_range_warns_then_abstains(recommender, rice):
    codes = {w["code"] for w in recommender.recommend(rice | {"rainfall": 320})["warnings"]}
    assert "outside_training_range" in codes
    with pytest.raises(OutOfDomainError, match="do not enter an annual total"):
        recommender.recommend(rice | {"rainfall": 900})
    with pytest.raises(OutOfDomainError):
        recommender.recommend(rice | {"ph": float("nan")})


def test_unusual_combination_is_flagged(recommender):
    row = {"N": 0, "P": 140, "K": 10, "temperature": 42, "humidity": 15, "ph": 9.5, "rainfall": 290}
    codes = {w["code"] for w in recommender.recommend(row)["warnings"]}
    assert "unusual_combination" in codes and "outside_training_range" not in codes


def test_missing_or_altered_artifact_is_refused(tmp_path):
    with pytest.raises(ArtifactError, match="not found"):
        Recommender(tmp_path)
    shutil.copy(ARTIFACTS / "model_card.json", tmp_path)
    (tmp_path / "model.joblib").write_bytes(b"not a model")
    with pytest.raises(ArtifactError, match="does not match"):
        Recommender(tmp_path)
