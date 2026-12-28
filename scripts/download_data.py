"""Download, verify and summarise the three Kaggle datasets, then write data/SOURCES.md.

    python -m scripts.download_data

Uses Kaggle's public download endpoint, so no API key is needed. The application itself never
needs this script: it runs from the CSV in the repository and the committed summaries.
"""
import io
import json
import urllib.request
import zipfile
from datetime import date

import pandas as pd

from ml.common import DATASET, FEATURES, LABEL, PROCESSED, ROOT, load_dataset, sha256, write_json

API = "https://www.kaggle.com/api/v1/datasets"
EXTERNAL = ROOT / "data" / "external"
DATASETS = {
    "crop": ("atharvaingle/crop-recommendation-dataset", ["Crop_recommendation.csv"]),
    "yield": ("akshatgupta7/crop-yield-in-indian-states-dataset", ["crop_yield.csv"]),
    "rainfall": (
        "rajanand/rainfall-in-india",
        ["rainfall in india 1901-2015.csv", "district wise rainfall normal.csv"],
    ),
}
# Yield-file crop name -> classifier label. Coconut (counted in nuts) and cotton lint (counted in bales)
# are left out because their units differ from the other crops.
YIELD_CROPS = {
    "Rice": "rice", "Maize": "maize", "Gram": "chickpea", "Arhar/Tur": "pigeonpeas",
    "Moong(Green Gram)": "mungbean", "Urad": "blackgram", "Masoor": "lentil",
    "Banana": "banana",
}
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def fetch(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as response:  # noqa: S310 - fixed https host
        return response.read()


def download(key: str) -> dict:
    slug, names = DATASETS[key]
    archive = zipfile.ZipFile(io.BytesIO(fetch(f"{API}/download/{slug}")))
    folder = EXTERNAL / key
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:  # only the files we expect, under names we chose
        (folder / name).write_bytes(archive.read(name))
    meta = json.loads(fetch(f"{API}/view/{slug}"))
    return {
        "url": f"https://www.kaggle.com/datasets/{slug}",
        "license": meta.get("licenseNameNullable") or "not stated by the publisher",
        "obtained": date.today().isoformat(),
        "files": {n: describe(folder / n) for n in names},
    }


def describe(path) -> dict:
    df = pd.read_csv(path)
    return {"rows": len(df), "columns": list(df.columns), "sha256": sha256(path),
            "missing_values": int(df.isna().sum().sum()), "duplicate_rows": int(df.duplicated().sum())}


def compare_with_repository() -> dict:
    ours, theirs = load_dataset(), load_dataset(EXTERNAL / "crop" / "Crop_recommendation.csv")
    key = [*FEATURES, LABEL]
    new_rows = len(pd.concat([ours, theirs])[key].drop_duplicates()) - len(ours[key].drop_duplicates())
    return {"byte_identical": sha256(DATASET) == sha256(EXTERNAL / "crop" / "Crop_recommendation.csv"),
            "rows_only_in_kaggle_copy": new_rows}


def summarise_yield() -> dict:
    df = pd.read_csv(EXTERNAL / "yield" / "crop_yield.csv")
    df["State"], df["Crop"] = df["State"].str.strip(), df["Crop"].str.strip()
    tg = df[(df["State"] == "Telangana") & df["Crop"].isin(YIELD_CROPS)]
    grouped = tg.groupby(["Crop", "Crop_Year"])[["Area", "Production"]].sum().reset_index()
    grouped = grouped[grouped["Area"] > 0]
    return {
        "scope": "Telangana, state level, all seasons combined",
        "years": [int(tg["Crop_Year"].min()), int(tg["Crop_Year"].max())],
        "definition": "sum of production / sum of area for each crop and year, in the source file's units",
        "unit": "t/ha (tonnes / hectares, as described by the publisher)",
        "crops": {
            YIELD_CROPS[crop]: [
                {"year": int(r.Crop_Year), "yield": round(r.Production / r.Area, 3)}
                for r in g.itertuples()
            ]
            for crop, g in grouped.groupby("Crop")
        },
    }


def summarise_rainfall() -> dict:
    df = pd.read_csv(EXTERNAL / "rainfall" / "rainfall in india 1901-2015.csv")
    tg = df[df["SUBDIVISION"] == "TELANGANA"]
    return {
        "scope": "IMD meteorological sub-division TELANGANA",
        "years": [int(tg["YEAR"].min()), int(tg["YEAR"].max())],
        "annual_mean_mm": round(tg["ANNUAL"].mean(), 1),
        "annual_sd_mm": round(tg["ANNUAL"].std(), 1),
        "monthly_mean_mm": [{"month": m.title(), "mm": round(tg[m].mean(), 1)} for m in MONTHS],
        "annual_mm": [{"year": int(r.YEAR), "mm": r.ANNUAL} for r in tg.itertuples()],
    }


def sources_markdown(p: dict) -> str:
    d, same = p["datasets"], p["comparison"]
    details = {
        "crop": ("Primary training dataset for the classifier (the repository copy is what is used).",
                 "No location, date, season or yield columns. Publisher says only that it was built by "
                 "\"augmenting\" rainfall, climate and fertiliser data for India.",
                 "N, P and K are described as a \"ratio\" with no unit or test method; rainfall has no time "
                 "window; exactly 100 rows per crop, so it is a constructed sample, not a field survey."),
        "yield": ("Supplemental history chart only. Never joined to the classification data.",
                  "Indian states and UTs, 1997-2020; Telangana rows cover 2013-2019 only.",
                  "State-level totals; fertiliser and pesticide appear to be area-scaled estimates; "
                  "coconut (nuts) and cotton (bales) use other production units, so both are excluded here."),
        "rainfall": ("Supplemental history chart only. Never fed to the classifier.",
                     "36 IMD meteorological sub-divisions, monthly, 1901-2015; district normals.",
                     "Historical and sub-divisional: it is not current and not farm-level. A few monthly "
                     "values are missing nationally; none are filled in."),
    }
    out = ["# Data sources", "",
           "Generated by `python -m scripts.download_data` from the files themselves. Do not edit by hand.", "",
           "## Repository dataset (used for training)", "",
           f"- File: `{DATASET.name}`", f"- SHA-256: `{sha256(DATASET)}`",
           f"- Byte-identical to the Kaggle copy below: **{same['byte_identical']}**",
           f"- Rows found only in the Kaggle copy: {same['rows_only_in_kaggle_copy']}. "
           "Nothing was merged, so no observation is duplicated.", ""]
    for key, item in d.items():
        purpose, coverage, limits = details[key]
        out += [f"## Kaggle: {DATASETS[key][0]}", "", f"- URL: <{item['url']}>",
                f"- Obtained: {item['obtained']}", f"- License stated on Kaggle: {item['license']}",
                f"- Purpose here: {purpose}", f"- Coverage: {coverage}", f"- Known limitations: {limits}", ""]
        for name, f in item["files"].items():
            out += [f"**{name}**", "", f"- Rows: {f['rows']}, missing values: {f['missing_values']}, "
                    f"duplicate rows: {f['duplicate_rows']}", f"- SHA-256: `{f['sha256']}`",
                    f"- Columns: {', '.join(f'`{c}`' for c in f['columns'])}", ""]
    out += ["## Redistribution", "",
            "The raw Kaggle downloads are not committed (`data/external/` is git-ignored). Two small "
            "Telangana summaries derived from the CC BY-SA 4.0 files are committed in "
            "`data/processed/history.json`; they carry the same CC BY-SA 4.0 terms and the credits above. "
            "The rainfall publisher credits the India Meteorological Department (Government Open Data "
            "License - India).", "",
            "## Agronomic references", "",
            "The advisory rules cite the sources listed in `rules/sources.json`. Crop requirement ranges in "
            "`rules/crop_profiles.json` are read from FAO EcoCrop by `python -m scripts.build_crop_profiles`.", ""]
    return "\n".join(out)


def main() -> None:
    try:
        datasets = {key: download(key) for key in DATASETS}
    except OSError as error:
        raise SystemExit(f"Download failed ({error}). The application still works from {DATASET.name}.") from error
    provenance = {"datasets": datasets, "comparison": compare_with_repository()}
    write_json(PROCESSED / "provenance.json", provenance)
    write_json(PROCESSED / "history.json", {"yield": summarise_yield(), "rainfall": summarise_rainfall()})
    (ROOT / "data" / "SOURCES.md").write_text(sources_markdown(provenance), encoding="utf-8", newline="\n")
    print(json.dumps(provenance["comparison"]))


if __name__ == "__main__":
    main()
