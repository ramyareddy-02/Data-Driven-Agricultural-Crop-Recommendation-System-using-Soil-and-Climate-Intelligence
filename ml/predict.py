"""Inference: load the saved artifact, rank three crops, explain the ranking and flag doubtful input."""
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn

from ml.common import ARTIFACTS, FEATURES, SEED, read_json, sha256

MARGIN = 0.25  # how far outside the training range (as a share of that range) is still answered
PHYSICAL = {"N": (0, None), "P": (0, None), "K": (0, None), "temperature": (-10, 60),
            "humidity": (0, 100), "ph": (0, 14), "rainfall": (0, None)}
WEAK_PROBABILITY = 0.05
NAMES = {"N": "Nitrogen", "P": "Phosphorus", "K": "Potassium", "temperature": "Temperature",
         "humidity": "Humidity", "ph": "Soil pH", "rainfall": "Rainfall"}

NUTRIENT_HINT = " The dataset does not state its N, P and K unit, so do not enter soil-test kg/ha."
HINTS = {"N": NUTRIENT_HINT, "P": NUTRIENT_HINT, "K": NUTRIENT_HINT,
         "rainfall": " The dataset does not state its rainfall period, so do not enter an annual total."}


class ArtifactError(RuntimeError):
    """The model artifact is missing, altered, or was written by another scikit-learn version."""


class OutOfDomainError(ValueError):
    """The input is so far from the training data that no recommendation should be made."""

    def __init__(self, problems: list[dict]):
        self.problems = problems
        super().__init__("; ".join(p["message"] for p in problems))


class Recommender:
    def __init__(self, folder: Path = ARTIFACTS):
        model_path, card_path = folder / "model.joblib", folder / "model_card.json"
        if not (model_path.exists() and card_path.exists()):
            raise ArtifactError("Model artifact not found. Run `python -m ml.train` first.")
        self.card = read_json(card_path)
        # joblib files can execute code when loaded, so check the hash before opening one.
        if sha256(model_path) != self.card["artifact_sha256"]:
            raise ArtifactError("Model artifact does not match its model card. Re-run `python -m ml.train`.")
        if sklearn.__version__ != self.card["scikit_learn_version"]:
            raise ArtifactError(f"Model needs scikit-learn {self.card['scikit_learn_version']}, "
                                f"found {sklearn.__version__}.")
        bundle = joblib.load(model_path)
        self.model, self.mean, self.std = bundle["pipeline"], bundle["mean"], bundle["std"]
        self.train_z = bundle["train_z"]
        self.classes = np.array(self.card["classes"])
        self.stats = self.card["feature_statistics"]
        self.crop_medians_z = np.array([
            [(self.card["crop_ranges"][c][f][1] - self.mean[i]) / self.std[i] for i, f in enumerate(FEATURES)]
            for c in self.classes])
        # Typical spacing of the training data: 99th percentile of each row's distance to its neighbour.
        d = ((self.train_z[:, None, :] - self.train_z[None, :, :]) ** 2).sum(axis=2)
        np.fill_diagonal(d, np.inf)
        self.distance_limit = float(np.percentile(np.sqrt(d.min(axis=1)), 99))

    def limits(self, feature: str) -> dict:
        """Training range, plus the wider range outside which the service abstains."""
        s = self.stats[feature]
        pad = MARGIN * (s["max"] - s["min"])
        low, high = PHYSICAL[feature]
        return {"train_min": s["min"], "train_max": s["max"],
                "accept_min": max(s["min"] - pad, low),
                "accept_max": s["max"] + pad if high is None else min(s["max"] + pad, high)}

    def probabilities(self, rows: np.ndarray) -> np.ndarray:
        return self.model.predict_proba(pd.DataFrame(np.atleast_2d(rows), columns=FEATURES))

    def _rank(self, rows: np.ndarray, p: np.ndarray) -> np.ndarray:
        """Crop indices of the top three per row. A forest often gives several crops exactly the same
        probability (usually 0); those ties go to the crop whose training median is closest to the input."""
        z = (rows - self.mean) / self.std
        distance = np.sqrt(((z[:, None, :] - self.crop_medians_z[None, :, :]) ** 2).sum(axis=2))
        return np.lexsort((distance, -p.round(9)), axis=1)[:, :3]

    def recommend(self, values: dict) -> dict:
        x = np.array([float(values[f]) for f in FEATURES])
        self._abstain_if_unsupported(x)
        warnings = self._warnings(x)

        # One batch call: the input, seven single-feature substitutions, then 100 jittered copies.
        medians = np.array([self.stats[f]["median"] for f in FEATURES])
        substituted = np.where(np.eye(7, dtype=bool), medians, x)
        noise = np.random.default_rng(SEED).normal(size=(100, 7)) * self.std * 0.1
        jittered = x + noise
        for i, f in enumerate(FEATURES):
            jittered[:, i] = jittered[:, i].clip(PHYSICAL[f][0], PHYSICAL[f][1])
        rows = np.vstack([x, substituted, jittered])
        p = self.probabilities(rows)
        ranked = self._rank(rows, p)

        order = ranked[0]
        candidates = [{"rank": r + 1, "crop": str(self.classes[i]), "probability": float(p[0, i]),
                       "weak": bool(p[0, i] < WEAK_PROBABILITY),
                       "feature_comparison": self._compare(x, str(self.classes[i]))}
                      for r, i in enumerate(order)]
        top3_sets = ranked[8:]
        same_top = float((top3_sets[:, 0] == order[0]).mean())
        if same_top < 0.8:
            warnings.append({"code": "unstable_ranking", "feature": None, "message":
                             f"Small measurement errors change the first-ranked crop in {1 - same_top:.0%} "
                             "of trials. Treat the leading crops as near-equal."})
        return {
            "candidates": candidates,
            "warnings": warnings,
            "reliability": "low" if warnings else "within training conditions",
            "explanation": {
                "method": "Change in the first-ranked crop's probability when one input is replaced by the "
                          "training median. Describes the model's behaviour, not cause and effect in a field.",
                "effects": sorted(({"feature": f, "name": NAMES[f], "value": float(x[i]),
                                    "replaced_with": float(medians[i]),
                                    "probability_change": float(p[0, order[0]] - p[1 + i, order[0]])}
                                   for i, f in enumerate(FEATURES)), key=lambda e: -abs(e["probability_change"])),
            },
            "sensitivity": {
                "method": "100 repeats with random noise of 0.1 training standard deviations on every input",
                "same_first_crop": same_top,
                "same_three_crops": float(np.mean([set(t) == set(order) for t in top3_sets])),
            },
        }

    def _abstain_if_unsupported(self, x) -> None:
        problems = []
        for f, v in zip(FEATURES, x, strict=True):
            lim = self.limits(f)
            if not (np.isfinite(v) and lim["accept_min"] <= v <= lim["accept_max"]):
                hint = HINTS.get(f, "")
                problems.append({"field": f, "message":
                                 f"{NAMES[f]} {v:g} is too far outside the training data "
                                 f"({lim['train_min']:.4g} to {lim['train_max']:.4g}) to give a recommendation.{hint}"})
        if problems:
            raise OutOfDomainError(problems)

    def _warnings(self, x) -> list[dict]:
        out = []
        for f, v in zip(FEATURES, x, strict=True):
            s = self.stats[f]
            if not s["min"] <= v <= s["max"]:
                out.append({"code": "outside_training_range", "feature": f, "message":
                            f"{NAMES[f]} {v:g} is outside the training range "
                            f"({s['min']:.4g} to {s['max']:.4g}). The model is extrapolating."})
        distance = float(np.sqrt((((x - self.mean) / self.std - self.train_z) ** 2).sum(axis=1)).min())
        if distance > self.distance_limit:
            out.append({"code": "unusual_combination", "feature": None, "message":
                        "This combination of values is unlike any training row "
                        f"(distance {distance:.2f}, usual limit {self.distance_limit:.2f}), even if each "
                        "value alone looks normal. Probabilities may not be meaningful."})
        return out

    def _compare(self, x, crop: str) -> list[dict]:
        out = []
        for f, v in zip(FEATURES, x, strict=True):
            low, median, high = self.card["crop_ranges"][crop][f]
            out.append({"feature": f, "name": NAMES[f], "value": float(v), "p05": low, "median": median,
                        "p95": high, "position": "below" if v < low else "above" if v > high else "within"})
        return out


if __name__ == "__main__":
    import json
    import sys

    row = dict(zip(FEATURES, map(float, sys.argv[1:8]), strict=True))
    print(json.dumps(Recommender().recommend(row), indent=2))
