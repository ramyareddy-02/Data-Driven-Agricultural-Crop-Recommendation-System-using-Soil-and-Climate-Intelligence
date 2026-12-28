# Data-Driven Agricultural Crop Recommendation System Using Climate and Soil Intelligence

**Telangana Crop Intelligence** is a final-year B.Tech project prototype. It takes seven soil and climate values, ranks
the three most suitable crops with a trained classifier, and adds sourced guidance for Telangana's agro-climatic zones
and for plains or plateau land.

It is an educational decision-support tool, not a certified farm advisory service.

## Run it

You need Python 3.11 or later and Node.js 22 or later. The trained model is included, so no training, API key or internet
connection is needed after installation. Run these from the repository folder, in PowerShell.

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
npm --prefix frontend ci
npm --prefix frontend run build
.venv\Scripts\python -m uvicorn backend.app.main:app --port 8000
```

Open <http://127.0.0.1:8000>. The API documentation page is at `/api/docs`; that one page loads its viewer from the
internet, and nothing else does.

On Linux or macOS use `python3.11 -m venv .venv` and `.venv/bin/python`.

**For frontend development**, keep the backend running and start `npm --prefix frontend run dev` in a second terminal.
It opens on port 5173 and forwards `/api` to port 8000.

## Results

Scores on 440 held-out rows. The full protocol, per-crop scores and plots are in
[docs/MODEL_EVALUATION.md](docs/MODEL_EVALUATION.md).

| Model | Accuracy | Macro-F1 | Top-3 accuracy | Log loss |
|---|---|---|---|---|
| Dummy baseline | 4.5% | 0.004 | 13.6% | 3.091 |
| Decision Tree | 98.0% | 0.979 | 98.2% | 0.737 |
| **Random Forest (selected)** | **99.3%** | **0.993** | **100.0%** | **0.053** |
| SVM | 98.9% | 0.989 | 100.0% | 0.177 |

**These scores do not predict real-world accuracy.** The dataset is constructed, with 100 rows for each of 22 crops in
narrow, well-separated ranges. See [docs/DATA_LIMITATIONS.md](docs/DATA_LIMITATIONS.md).

## How it works

Two layers are kept apart on purpose:

- **Layer A, machine learning.** A Random Forest uses N, P, K, temperature, humidity, pH and rainfall. The data has no
  location column, so the model knows nothing about regions.
- **Layer B, regional rules.** 23 explicit rules use the zone, landscape, season and irrigation you select. Each one
  names its source, version and trigger. Rules never change the ranking or the probabilities.

## Project layout

| Path | Contents |
|---|---|
| `Crop_recommendation.csv` | Original training dataset, unchanged |
| `ml/` | Audit, training, evaluation, inference, saved model and generated reports |
| `rules/` | Zones, landscape rules, crop profiles and the source list |
| `backend/app/` | FastAPI service: `main.py`, `schemas.py`, `advisory.py` |
| `frontend/src/` | React dashboard |
| `scripts/` | Reproducible downloads of the Kaggle data and FAO crop profiles |
| `data/` | `SOURCES.md` and small processed summaries |
| `tests/` | Data, model, API, rule and frontend-contract tests |
| `docs/` | Academic documentation |

## Test

```powershell
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m ruff check .
npm --prefix frontend run lint
```

## Rebuild the model

Training takes about a minute. The random seed is fixed, so the scores are repeatable; the date, timings and file hash change.

```powershell
.venv\Scripts\python -m ml.audit
.venv\Scripts\python -m ml.train
.venv\Scripts\python -m ml.evaluate
.venv\Scripts\python -m ml.write_report
```

To download the external data and crop profiles again (this needs internet):

```powershell
.venv\Scripts\python -m scripts.download_data
.venv\Scripts\python -m scripts.build_crop_profiles
```

## API

| Endpoint | Returns |
|---|---|
| `GET /api/v1/health` | Service status, model availability and version |
| `GET /api/v1/metadata` | Input names, units, accepted ranges, crops, model details |
| `POST /api/v1/recommend` | Three ranked crops, explanation, warnings, guidance and sources |
| `GET /api/v1/models/metrics` | Measured results for all models |
| `GET /api/v1/datasets/summary` | Dataset statistics and provenance |
| `GET /api/v1/datasets/history` | Past Telangana yield and rainfall, for background only |
| `GET /api/v1/regions` | Zones, districts, rules and sources |

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [How the project meets the approved abstract](docs/ABSTRACT_ALIGNMENT.md)
- [Model evaluation](docs/MODEL_EVALUATION.md)
- [Data limitations](docs/DATA_LIMITATIONS.md)
- [Data sources](data/SOURCES.md)
- [Viva preparation](docs/VIVA_PREPARATION.md)
- [Five-minute demonstration script](docs/DEMO_SCRIPT.md)

## Not built

Live weather, a map, Telugu text and yield prediction are future work. The reasons are in
[docs/ABSTRACT_ALIGNMENT.md](docs/ABSTRACT_ALIGNMENT.md).
