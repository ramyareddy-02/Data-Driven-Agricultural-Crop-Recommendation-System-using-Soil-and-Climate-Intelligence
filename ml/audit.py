"""Data-quality audit and exploratory analysis of the training CSV.

    python -m ml.audit      -> ml/reports/dataset_summary.json and ml/reports/figures/eda_*.png
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

from ml.common import DATASET, FEATURES, LABEL, REPORTS, load_dataset, sha256, write_json

FIGURES = REPORTS / "figures"
NEAR_DUPLICATE_DISTANCE = 0.10  # Euclidean distance over seven standardised features

LIMITATIONS = [
    "N, P and K have no stated unit or laboratory method (the publisher calls them a ratio). "
    "They must not be read as kg/ha from a Soil Health Card.",
    "Rainfall is in mm but its time window is not stated. Do not read it as annual or daily rainfall.",
    "There is no district, landscape, season, irrigation, soil-type or yield column, so the "
    "classifier cannot learn regional effects or predict yield.",
    "Every crop has exactly 100 rows. This is a constructed, balanced sample, not a field survey, "
    "so class frequencies say nothing about how common a crop is.",
    "Crops occupy narrow, well-separated feature ranges, which makes classification much easier "
    "than recommending a crop for a real field.",
]


def eta_squared(df, feature) -> float:
    """Share of a feature's variance that lies between crops (1.0 = crops fully separated)."""
    grand = df[feature].mean()
    groups = df.groupby(LABEL)[feature]
    between = (groups.size() * (groups.mean() - grand) ** 2).sum()
    return float(between / ((df[feature] - grand) ** 2).sum())


def summarise(df) -> dict:
    counts = df[LABEL].value_counts().sort_index()
    q1, q3 = df[FEATURES].quantile(0.25), df[FEATURES].quantile(0.75)
    iqr = q3 - q1
    outliers = ((df[FEATURES] < q1 - 1.5 * iqr) | (df[FEATURES] > q3 + 1.5 * iqr)).sum()

    z = StandardScaler().fit_transform(df[FEATURES])
    distance, index = NearestNeighbors(n_neighbors=2).fit(z).kneighbors(z)
    labels = df[LABEL].to_numpy()

    features = {}
    for f in FEATURES:
        density, edges = np.histogram(df[f], bins=20)
        features[f] = {
            "min": float(df[f].min()), "max": float(df[f].max()), "mean": float(df[f].mean()),
            "std": float(df[f].std()), "median": float(df[f].median()), "skew": float(df[f].skew()),
            "iqr_outliers": int(outliers[f]), "between_crop_variance_share": eta_squared(df, f),
            "histogram": [{"from": float(a), "to": float(b), "count": int(c)}
                          for a, b, c in zip(edges[:-1], edges[1:], density, strict=True)],
        }
    by_crop = df.groupby(LABEL)[FEATURES].agg(["min", "median", "max"])
    return {
        "file": DATASET.name, "sha256": sha256(DATASET), "rows": len(df), "columns": list(df.columns),
        "crops": len(counts), "rows_per_crop": {k: int(v) for k, v in counts.items()},
        "balanced": bool(counts.nunique() == 1),
        "missing_values": int(df.isna().sum().sum()), "duplicate_rows": int(df.duplicated().sum()),
        "near_duplicates": {
            "definition": f"nearest neighbour closer than {NEAR_DUPLICATE_DISTANCE} in standardised feature space",
            "rows": int((distance[:, 1] < NEAR_DUPLICATE_DISTANCE).sum()),
        },
        "nearest_neighbour_same_crop_share": float((labels == labels[index[:, 1]]).mean()),
        "features": features,
        "correlation": df[FEATURES].corr().round(4).to_dict(),
        "ranges_by_crop": {crop: {f: [float(row[(f, s)]) for s in ("min", "median", "max")] for f in FEATURES}
                           for crop, row in by_crop.iterrows()},
        "limitations": LIMITATIONS,
        "handling": "Unusual rows are reported, not removed or altered.",
    }


def save(fig, name) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / name, dpi=130, bbox_inches="tight", metadata={"Software": None})
    plt.close(fig)


def plots(df, summary) -> None:
    fig, ax = plt.subplots(figsize=(7, 6))
    counts = summary["rows_per_crop"]
    ax.barh(list(counts)[::-1], list(counts.values())[::-1], color="#1b7a4b", height=0.7)
    ax.set(xlabel="Rows", title="Rows per crop")
    save(fig, "eda_label_distribution.png")

    fig, axes = plt.subplots(2, 4, figsize=(14, 6))
    for ax, f in zip(axes.flat, FEATURES, strict=False):
        ax.hist(df[f], bins=30, color="#1b7a4b", edgecolor="white", linewidth=0.5)
        ax.set_title(f)
    axes.flat[-1].axis("off")
    fig.suptitle("Feature distributions (all 2,200 rows)" if len(df) == 2200 else "Feature distributions")
    fig.tight_layout()
    save(fig, "eda_distributions.png")

    corr = df[FEATURES].corr()
    fig, ax = plt.subplots(figsize=(6.5, 5.5))
    image = ax.imshow(corr, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(7), FEATURES, rotation=45, ha="right")
    ax.set_yticks(range(7), FEATURES)
    for i in range(7):
        for j in range(7):
            v = corr.iloc[i, j]
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", color="white" if abs(v) > 0.6 else "black", fontsize=8)
    fig.colorbar(image, label="Pearson correlation")
    ax.set_title("Feature correlation")
    save(fig, "eda_correlation.png")

    fig, axes = plt.subplots(1, 7, figsize=(18, 7), sharey=True)
    crops = sorted(df[LABEL].unique())[::-1]
    for ax, f in zip(axes, FEATURES, strict=True):
        ax.boxplot([df.loc[df[LABEL] == c, f] for c in crops], orientation="horizontal", widths=0.6,
                   flierprops={"markersize": 2}, medianprops={"color": "#b4530a"})
        ax.set_title(f)
    axes[0].set_yticks(range(1, len(crops) + 1), crops)
    fig.suptitle("Feature ranges by crop")
    fig.tight_layout()
    save(fig, "eda_ranges_by_crop.png")


def main() -> None:
    df = load_dataset()
    summary = summarise(df)
    write_json(REPORTS / "dataset_summary.json", summary)
    plots(df, summary)
    print({k: summary[k] for k in ("rows", "crops", "balanced", "missing_values", "duplicate_rows",
                                   "near_duplicates", "nearest_neighbour_same_crop_share")})
    print({f: (round(v["between_crop_variance_share"], 3), v["iqr_outliers"])
           for f, v in summary["features"].items()})


if __name__ == "__main__":
    main()
