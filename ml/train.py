"""Tune the candidate models on the training partition, select one, and save the artifact.

    python -m ml.train

Selection rule, fixed before any result was seen:
  1. Tune each model by 5-fold stratified CV inside the training partition, refitting on macro-F1.
  2. Find the best mean CV macro-F1. Keep every model within one standard error of it.
  3. Of those, choose the lowest mean CV log loss, because the application shows probabilities.
  4. If the winner is not already calibrated, compare it with a sigmoid-calibrated copy under the
     same CV and keep the copy only if its log loss is lower and its macro-F1 is within one SE.
The held-out test partition is never touched here; see ml/evaluate.py.
"""
import time
from datetime import UTC, datetime
from textwrap import dedent

import joblib
import numpy as np
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import make_scorer, top_k_accuracy_score
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

from ml.common import (
    ARTIFACTS,
    CV_FOLDS,
    DATASET,
    FEATURES,
    LABEL,
    REPORTS,
    SEED,
    TEST_SIZE,
    load_dataset,
    sha256,
    split,
    write_json,
)

MODEL_VERSION = "1.0.0"
JOBS = 6
CV = StratifiedKFold(CV_FOLDS, shuffle=True, random_state=SEED)


def top3(y_true, y_score, **kwargs):
    return top_k_accuracy_score(y_true, y_score, k=3, labels=np.unique(y_true))


SCORING = {
    "f1_macro": "f1_macro",
    "accuracy": "accuracy",
    "neg_log_loss": "neg_log_loss",
    "top3": make_scorer(top3, response_method="predict_proba"),
}


def experiments() -> dict:
    """name -> (estimator, parameter grid). Every step that learns from data is inside the estimator."""
    svm = Pipeline([("scale", StandardScaler()), ("svc", SVC(random_state=SEED))])
    return {
        "Dummy baseline": (DummyClassifier(strategy="prior"), {}),
        "Decision Tree": (
            DecisionTreeClassifier(random_state=SEED),
            {"criterion": ["gini", "entropy"], "max_depth": [None, 10, 15], "min_samples_leaf": [1, 2, 5]},
        ),
        "Random Forest": (
            RandomForestClassifier(random_state=SEED),
            {"n_estimators": [100, 300], "max_features": ["sqrt", 0.6], "min_samples_leaf": [1, 2]},
        ),
        # SVC has no native probabilities, so it is always wrapped in a sigmoid (Platt) calibrator.
        "SVM": (
            CalibratedClassifierCV(svm, method="sigmoid", ensemble=False,
                                   cv=StratifiedKFold(5, shuffle=True, random_state=SEED)),
            {"estimator__svc__kernel": ["rbf", "linear"], "estimator__svc__C": [1, 10, 100]},
        ),
    }


def summarise_cv(results: dict, index: int | None = None) -> dict:
    """Mean, standard deviation and per-fold values for each metric (log loss with its natural sign)."""
    out = {}
    for metric in SCORING:
        if index is None:
            folds = results[f"test_{metric}"]
        else:
            folds = np.array([results[f"split{i}_test_{metric}"][index] for i in range(CV_FOLDS)])
        if metric == "neg_log_loss":
            metric, folds = "log_loss", -folds
        out[metric] = {"mean": float(folds.mean()), "std": float(folds.std(ddof=1)),
                       "folds": [float(v) for v in folds]}
    return out


def select(cv: dict) -> tuple[str, list[str], float]:
    """Apply steps 2 and 3 of the rule. Returns (winner, shortlist, macro-F1 threshold)."""
    best = max(cv, key=lambda m: cv[m]["f1_macro"]["mean"])
    f1 = cv[best]["f1_macro"]
    threshold = f1["mean"] - f1["std"] / np.sqrt(CV_FOLDS)
    shortlist = [m for m in cv if cv[m]["f1_macro"]["mean"] >= threshold]
    return min(shortlist, key=lambda m: cv[m]["log_loss"]["mean"]), shortlist, float(threshold)


def feature_statistics(x) -> dict:
    return {f: {"min": float(x[f].min()), "p05": float(x[f].quantile(0.05)), "median": float(x[f].median()),
                "p95": float(x[f].quantile(0.95)), "max": float(x[f].max()), "std": float(x[f].std())}
            for f in FEATURES}


def main() -> None:
    df = load_dataset()
    x_train, _, y_train, _ = split(df)

    candidates, cv, params, seconds = {}, {}, {}, {}
    for name, (estimator, grid) in experiments().items():
        search = GridSearchCV(estimator, grid, scoring=SCORING, refit="f1_macro", cv=CV, n_jobs=JOBS)
        start = time.perf_counter()
        search.fit(x_train, y_train)
        candidates[name] = search.best_estimator_
        params[name] = search.best_params_
        cv[name] = summarise_cv(search.cv_results_, search.best_index_)
        seconds[name] = {"fit_best_model": float(search.refit_time_),
                         "full_search": time.perf_counter() - start,
                         "configurations": len(search.cv_results_["params"])}
        print(f"{name:15s} macro-F1 {cv[name]['f1_macro']['mean']:.4f} +/- {cv[name]['f1_macro']['std']:.4f}  "
              f"log loss {cv[name]['log_loss']['mean']:.4f}  {params[name]}")

    winner, shortlist, threshold = select(cv)
    model, calibration = candidates[winner], {"method": "sigmoid (built in)", "compared": None}
    if not isinstance(model, CalibratedClassifierCV):
        wrapped = CalibratedClassifierCV(experiments()[winner][0].set_params(**params[winner]),
                                         method="sigmoid", cv=5)
        calibrated = summarise_cv(cross_validate(wrapped, x_train, y_train, cv=CV, scoring=SCORING, n_jobs=JOBS))
        use = (calibrated["log_loss"]["mean"] < cv[winner]["log_loss"]["mean"]
               and calibrated["f1_macro"]["mean"] >= threshold)
        calibration = {"method": "sigmoid" if use else "none (sigmoid calibration did not lower CV log loss)",
                       "compared": {"uncalibrated": cv[winner], "sigmoid": calibrated}}
        if use:
            model = wrapped.fit(x_train, y_train)
    print(f"Selected {winner}; shortlist {shortlist}; calibration: {calibration['method']}")

    # Shipped model = fitted on the training partition only, so the reported test metrics describe it.
    std = x_train.std()
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    joblib.dump({"pipeline": model, "train_z": ((x_train - x_train.mean()) / std).to_numpy(),
                 "mean": x_train.mean().to_numpy(), "std": std.to_numpy()},
                ARTIFACTS / "model.joblib", compress=3)
    joblib.dump(candidates, ARTIFACTS / "candidates.joblib")

    by_crop = x_train.groupby(y_train).quantile([0.05, 0.5, 0.95])
    write_json(ARTIFACTS / "model_card.json", {
        "model_version": MODEL_VERSION,
        "algorithm": winner,
        "parameters": params[winner],
        "calibration": calibration["method"],
        "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "scikit_learn_version": sklearn.__version__,
        "artifact_sha256": sha256(ARTIFACTS / "model.joblib"),
        "dataset": {"file": DATASET.name, "sha256": sha256(DATASET), "rows": len(df)},
        "feature_order": FEATURES,
        "classes": [str(c) for c in model.classes_],
        "split": {"method": "stratified random split", "test_size": TEST_SIZE, "seed": SEED,
                  "train_rows": len(x_train), "test_rows": len(df) - len(x_train)},
        "feature_statistics": feature_statistics(x_train),
        "crop_ranges": {str(crop): {f: [float(by_crop.loc[(crop, q), f]) for q in (0.05, 0.5, 0.95)]
                                    for f in FEATURES} for crop in model.classes_},
    })
    write_json(REPORTS / "cv_results.json", {
        "procedure": dedent(__doc__.split("any result was seen:\n")[1]).strip(),
        "folds": CV_FOLDS, "selected": winner, "shortlist": shortlist, "macro_f1_threshold": threshold,
        "calibration": calibration, "label_column": LABEL,
        "models": {m: {"parameters": params[m], "cv": cv[m], "seconds": seconds[m]} for m in cv},
    })


if __name__ == "__main__":
    main()
