# Architecture

```mermaid
flowchart LR
  subgraph offline["Offline: run once by a developer"]
    CSV[Crop_recommendation.csv] --> AUDIT[ml/audit.py]
    CSV --> TRAIN[ml/train.py]
    TRAIN --> ART[(model.joblib and model_card.json)]
    ART --> EVAL[ml/evaluate.py]
    EVAL --> REP[(metrics.json and plots)]
    FAO[FAO EcoCrop] --> PROF[(crop_profiles.json)]
  end
  subgraph service["FastAPI service"]
    CHECK[Validate input] --> A[Layer A: classifier]
    CHECK --> B[Layer B: regional rules]
    A -- three crop names --> B
    A --> OUT[Response]
    B --> OUT
  end
  ART --> A
  PROF --> B
  RULES[(rules/*.json)] --> B
  REP --> UI
  UI[React dashboard] --> CHECK
  OUT --> UI
```

Data flows from Layer A to Layer B only. The rules receive the three crop names so that they can add crop-specific
precautions. Nothing flows back, so a rule cannot alter a rank or a probability. The test
`test_landscape_changes_guidance_but_never_the_ranking` checks this.

## Components

| Component | Responsibility |
|---|---|
| `ml/common.py` | Paths, feature order, dataset validation, the single train/test split |
| `ml/audit.py` | Data-quality report and exploratory plots |
| `ml/train.py` | Tuning, selection rule, artifact and model card |
| `ml/evaluate.py` | One scoring run on the held-out rows |
| `ml/predict.py` | Artifact checks, ranking, explanation, warnings, abstention |
| `backend/app/advisory.py` | Rule matching and citations |
| `backend/app/schemas.py` | Request and response models |
| `backend/app/main.py` | Endpoints, errors, structured logs, serving the built web app |

## What happens in one recommendation

1. **Validation.** Pydantic rejects missing, non-numeric and physically impossible values.
2. **Abstention.** A value more than 25% of the training range beyond that range is refused with HTTP 422. A milder
   excess gives a warning.
3. **Combination check.** The distance to the nearest training row is compared with the 99th percentile of normal
   spacing. A strange combination gives a warning, even if each value alone is normal.
4. **Ranking.** Crops are sorted by predicted probability. A forest can give several crops exactly the same
   probability, often zero. Such ties go to the crop whose training median is nearest to the input. Crops under 5%
   are labelled as having little support.
5. **Explanation.** Each input in turn is replaced by the training median, and the change in the first crop's
   probability is reported. This describes the model, not cause and effect.
6. **Sensitivity.** The ranking is repeated 100 times with small random noise. If the first crop changes in more than 20%
   of trials, a warning appears.
7. **Guidance.** Every rule whose conditions all match is returned with its source, version and trigger.

## Rules

A rule in `rules/landscape_precautions.json` looks like this:

```json
{
  "id": "PLT-01", "version": "1.0.0", "category": "erosion", "scope": "field",
  "when": {"landscape": ["plateau"]},
  "title": "...", "guidance": "...", "sources": ["crida-rainwater-2025"]
}
```

`when` can test the zone, landscape, season and irrigation, and facts derived from FAO data, such as whether the
zone's rainfall is below what a crop needs. Agro-climatic zone and landscape are separate inputs. Choosing a district
fills in the zone but never the landscape.

## Failure handling

| Situation | Behaviour |
|---|---|
| Model file missing, altered, or from another scikit-learn version | Service starts, `/health` says `degraded`, predictions return 503 with the reason |
| Reports not generated | Those endpoints return 503 |
| Invalid or unsupported input | 422 with the field and a plain message |
| API not reachable | The dashboard says so |

The model file is checked against its recorded SHA-256 before loading, because joblib files can run code. This detects
damage and accidental replacement. It does not stop someone who can change both files.

## Technology choices

- **One process.** FastAPI serves both the API and the built dashboard, so a demonstration needs one command.
- **No database or login.** Nothing is stored on the server. The last result is kept in the browser tab only.
- **Files for rules.** JSON rules can be read and reviewed by an agronomist without reading code.
