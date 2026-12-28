"""Score every tuned candidate once on the untouched test partition.

    python -m ml.evaluate   (after python -m ml.train)

Model selection already happened in ml/train.py using training-partition CV only. Nothing here
feeds back into it.
"""
import time

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.inspection import permutation_importance
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    log_loss,
    top_k_accuracy_score,
)

from ml.common import ARTIFACTS, FEATURES, REPORTS, SEED, load_dataset, read_json, split, write_json

FIGURES = REPORTS / "figures"


def reliability(y_true, proba, classes, bins=10) -> dict:
    """Top-1 reliability curve and expected calibration error (ECE)."""
    confidence, predicted = proba.max(axis=1), classes[proba.argmax(axis=1)]
    correct = predicted == np.asarray(y_true)
    which = np.minimum((confidence * bins).astype(int), bins - 1)
    rows, ece = [], 0.0
    for b in range(bins):
        mask = which == b
        if mask.any():
            rows.append({"bin": f"{b / bins:.1f}-{(b + 1) / bins:.1f}", "count": int(mask.sum()),
                         "mean_probability": float(confidence[mask].mean()),
                         "observed_accuracy": float(correct[mask].mean())})
            ece += mask.mean() * abs(confidence[mask].mean() - correct[mask].mean())
    return {"expected_calibration_error": float(ece), "bins": rows}


def latency_ms(model, x, calls=60) -> dict:
    model.predict_proba(x.iloc[[0]])
    times = []
    for i in range(calls):
        start = time.perf_counter()
        model.predict_proba(x.iloc[[i % len(x)]])
        times.append((time.perf_counter() - start) * 1000)
    return {"median": float(np.median(times)), "p95": float(np.percentile(times, 95)), "calls": calls}


def score(model, x, y) -> dict:
    classes = model.classes_
    proba = model.predict_proba(x)
    predicted = classes[proba.argmax(axis=1)]
    report = classification_report(y, predicted, output_dict=True, zero_division=0)
    return {
        "accuracy": float(accuracy_score(y, predicted)),
        "f1_macro": float(f1_score(y, predicted, average="macro", zero_division=0)),
        "f1_weighted": float(f1_score(y, predicted, average="weighted", zero_division=0)),
        "precision_macro": report["macro avg"]["precision"], "recall_macro": report["macro avg"]["recall"],
        "top3_accuracy": float(top_k_accuracy_score(y, proba, k=3, labels=classes)),
        "log_loss": float(log_loss(y, proba, labels=classes)),
        "errors": int((predicted != np.asarray(y)).sum()),
        "per_class": {str(c): {k: float(v) for k, v in report[str(c)].items()} for c in classes},
        "confusion_matrix": confusion_matrix(y, predicted, labels=classes).tolist(),
        "calibration": reliability(y, proba, classes),
        "latency_ms": latency_ms(model, x),
    }


def noise_test(model, x, y, std) -> list[dict]:
    """Accuracy when Gaussian measurement noise is added to the test inputs."""
    rng = np.random.default_rng(SEED)
    rows = []
    for level in (0.0, 0.1, 0.25, 0.5):
        accuracy = [accuracy_score(y, model.predict(x + rng.normal(size=x.shape) * std * level)) for _ in range(5)]
        rows.append({"noise_in_std": level, "accuracy": float(np.mean(accuracy))})
    return rows


def save(fig, name) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / name, dpi=130, bbox_inches="tight", metadata={"Software": None})
    plt.close(fig)


def plots(results, classes, importance, selected) -> None:
    for name, r in results.items():
        matrix = np.array(r["confusion_matrix"])
        fig, ax = plt.subplots(figsize=(9, 8))
        ax.imshow(matrix, cmap="Blues")
        for i, j in zip(*np.nonzero(matrix), strict=True):
            ax.text(j, i, matrix[i, j], ha="center", va="center", fontsize=8,
                    color="white" if matrix[i, j] > matrix.max() / 2 else "black")
        ax.set_xticks(range(len(classes)), classes, rotation=90)
        ax.set_yticks(range(len(classes)), classes)
        ax.set(xlabel="Predicted", ylabel="Actual", title=f"{name}: test-set confusion matrix")
        save(fig, f"confusion_{name.lower().replace(' ', '_')}.png")

    names = list(results)
    fig, axes = plt.subplots(1, 3, figsize=(14, 3.6))
    for ax, (key, title) in zip(axes, [("f1_macro", "Macro-F1"), ("top3_accuracy", "Top-3 accuracy"),
                                       ("log_loss", "Log loss (lower is better)")], strict=True):
        bars = ax.barh(names[::-1], [results[n][key] for n in names[::-1]], color="#1b7a4b", height=0.6)
        ax.bar_label(bars, fmt="%.3f", padding=3)
        ax.set_title(title)
        ax.margins(x=0.18)
    fig.suptitle("Held-out test results")
    fig.tight_layout()
    save(fig, "model_comparison.png")

    fig, ax = plt.subplots(figsize=(7, 4))
    ordered = sorted(importance, key=lambda r: r["mean"])
    ax.barh([r["feature"] for r in ordered], [r["mean"] for r in ordered],
            xerr=[r["std"] for r in ordered], color="#1b7a4b", height=0.6)
    ax.set(xlabel="Drop in macro-F1 when the feature is shuffled", title=f"{selected}: permutation importance")
    save(fig, "permutation_importance.png")

    fig, ax = plt.subplots(figsize=(5, 5))
    bins = results[selected]["calibration"]["bins"]
    ax.plot([0, 1], [0, 1], "--", color="gray", label="Perfect calibration")
    ax.plot([b["mean_probability"] for b in bins], [b["observed_accuracy"] for b in bins], "o-",
            color="#1b7a4b", label=selected)
    ax.set(xlabel="Mean top-1 probability", ylabel="Observed accuracy", title="Reliability (test set)")
    ax.legend()
    save(fig, "reliability.png")


def main() -> None:
    _, x_test, _, y_test = split(load_dataset())
    card, cv = read_json(ARTIFACTS / "model_card.json"), read_json(REPORTS / "cv_results.json")
    candidates = joblib.load(ARTIFACTS / "candidates.joblib")
    bundle = joblib.load(ARTIFACTS / "model.joblib")
    selected = card["algorithm"]
    candidates[selected] = bundle["pipeline"]  # score exactly what is shipped

    results = {name: score(model, x_test, y_test) for name, model in candidates.items()}
    shuffled = permutation_importance(bundle["pipeline"], x_test, y_test, scoring="f1_macro",
                                      n_repeats=10, random_state=SEED, n_jobs=6)
    importance = sorted(({"feature": f, "mean": float(m), "std": float(s)} for f, m, s in
                         zip(FEATURES, shuffled.importances_mean, shuffled.importances_std, strict=True)),
                        key=lambda r: -r["mean"])
    write_json(REPORTS / "metrics.json", {
        "model_version": card["model_version"], "selected": selected, "dataset_sha256": card["dataset"]["sha256"],
        "split": card["split"], "classes": card["classes"], "selection": {
            k: cv[k] for k in ("procedure", "folds", "shortlist", "macro_f1_threshold", "calibration")},
        "models": {n: {**cv["models"][n], "test": results[n]} for n in results},
        "permutation_importance": importance,
        "noise_robustness": noise_test(bundle["pipeline"], x_test, y_test, bundle["std"]),
    })
    plots(results, card["classes"], importance, selected)
    for n, r in results.items():
        print(f"{n:15s} acc {r['accuracy']:.4f} F1 {r['f1_macro']:.4f} top3 {r['top3_accuracy']:.4f} "
              f"logloss {r['log_loss']:.4f} ECE {r['calibration']['expected_calibration_error']:.3f} "
              f"{r['latency_ms']['median']:.1f} ms")
    print(importance)


if __name__ == "__main__":
    main()
