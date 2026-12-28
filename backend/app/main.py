"""FastAPI service.

    python -m uvicorn backend.app.main:app

Serves the API under /api/v1 and, when frontend/dist exists, the built web app at /.
"""
import json
import logging
import time
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.app.advisory import Advisor
from backend.app.schemas import RecommendRequest, RecommendResponse
from ml.common import ARTIFACTS, FEATURES, PROCESSED, REPORTS, ROOT, read_json
from ml.predict import NAMES, ArtifactError, OutOfDomainError, Recommender

UNITS = {"N": "dataset scale (unit not stated)", "P": "dataset scale (unit not stated)",
         "K": "dataset scale (unit not stated)", "temperature": "°C", "humidity": "%", "ph": "pH",
         "rainfall": "mm (time window not stated)"}
DISCLAIMER = ("Educational decision-support prototype, not a certified farm advisory service. Probabilities are "
              "classifier estimates on a constructed dataset. They are not yield, profit or crop-survival "
              "chances. Confirm any decision with a soil test and your local agriculture officer.")
ADVISORY_NOTE = ("Regional guidance comes from documented rules, not from the model. It did not change the "
                 "ranking or the probabilities: the training data contains no regional information.")
ATTRIBUTION = ["Training data: Crop Recommendation Dataset, Atharva Ingle (Kaggle, Apache 2.0)",
               "Zones: Sri Konda Laxman Telangana Horticultural University",
               "Crop requirements: FAO EcoCrop"]


class JsonFormatter(logging.Formatter):
    def format(self, record):
        entry = {"time": datetime.now(UTC).isoformat(timespec="milliseconds"), "level": record.levelname,
                 "message": record.getMessage(), **getattr(record, "fields", {})}
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry)


log = logging.getLogger("crop-intelligence")
if not log.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    log.propagate = False


def report(path: Path) -> dict:
    if not path.exists():
        raise HTTPException(503, f"{path.name} has not been generated. See README: 'Rebuild the model'.")
    return read_json(path)


def create_app(artifacts: Path = ARTIFACTS, reports: Path = REPORTS) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.recommender, app.state.model_error = None, None
        try:
            app.state.recommender = Recommender(artifacts)
        except ArtifactError as error:  # keep serving so /health can say what is wrong
            app.state.model_error = str(error)
            log.error("model unavailable", extra={"fields": {"reason": str(error)}})
        yield

    app = FastAPI(title="Telangana Crop Intelligence API", version="1.0.0", lifespan=lifespan,
                  docs_url="/api/docs", openapi_url="/api/openapi.json")
    advisor = Advisor()

    def recommender() -> Recommender:
        if app.state.recommender is None:
            raise HTTPException(503, app.state.model_error)
        return app.state.recommender

    @app.middleware("http")
    async def log_request(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        if request.url.path.startswith("/api"):
            log.info("request", extra={"fields": {
                "method": request.method, "path": request.url.path, "status": response.status_code,
                "ms": round((time.perf_counter() - start) * 1000, 1)}})
        return response

    @app.exception_handler(OutOfDomainError)
    async def abstain(_: Request, error: OutOfDomainError):
        # Same shape as FastAPI's own validation errors, so clients handle one format.
        return JSONResponse(status_code=422, content={"detail": [
            {"type": "out_of_domain", "loc": ["body", p["field"]], "msg": p["message"]} for p in error.problems]})

    @app.get("/api/v1/health")
    def health():
        model = app.state.recommender
        return {"status": "ok" if model else "degraded", "model_available": model is not None,
                "model_version": model.card["model_version"] if model else None, "detail": app.state.model_error}

    @app.get("/api/v1/metadata")
    def metadata():
        model = recommender()
        card = model.card
        return {
            "features": [{"name": f, "label": NAMES[f], "unit": UNITS[f], **model.limits(f),
                          "median": model.stats[f]["median"]} for f in FEATURES],
            "crops": [{"id": c, "name": advisor.crops[c]["name"]} for c in card["classes"]],
            "options": {"landscape": ["plains", "plateau"], "season": ["kharif", "rabi", "summer"],
                        "irrigation": ["rainfed", "limited", "assured"], "zone": list(advisor.zones)},
            "model": {k: card[k] for k in ("model_version", "algorithm", "parameters", "calibration", "trained_at",
                                           "scikit_learn_version", "dataset", "split")},
            "constraints": "Values outside the training range raise a warning. Values more than 25% of the "
                           "range beyond it are refused.",
            "disclaimer": DISCLAIMER,
        }

    @app.post("/api/v1/recommend", response_model=RecommendResponse)
    def recommend(body: RecommendRequest):
        model = recommender()
        if body.district:
            zone = advisor.district_zone.get(body.district)
            if zone is None:
                raise _invalid("district", f"Unknown Telangana district: {body.district}")
            if body.zone and body.zone != zone:
                raise _invalid("zone", f"{body.district} is in the {zone} zone, not {body.zone}")
            body = body.model_copy(update={"zone": zone})
        values = {f: getattr(body, f) for f in FEATURES}
        result = model.recommend(values)
        for c in result["candidates"]:
            c["profile"] = advisor.crops[c["crop"]]
            c["name"] = c["profile"]["name"]
        return {
            **result,
            "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "inputs": body,
            "advisories": advisor.advise([c["crop"] for c in result["candidates"]], values, body.zone,
                                         body.landscape, body.season, body.irrigation),
            "advisory_note": ADVISORY_NOTE,
            "model": {k: model.card[k] for k in ("model_version", "algorithm", "calibration", "trained_at")},
            "rules_version": advisor.rules_version,
            "attribution": ATTRIBUTION,
            "disclaimer": DISCLAIMER,
        }

    @app.get("/api/v1/models/metrics")
    def metrics():
        return report(reports / "metrics.json")

    @app.get("/api/v1/datasets/summary")
    def dataset_summary():
        return {**report(reports / "dataset_summary.json"), "provenance": report(PROCESSED / "provenance.json")}

    @app.get("/api/v1/datasets/history")
    def history():
        """Supplemental Telangana yield and rainfall history. Never used by the model."""
        return report(PROCESSED / "history.json")

    @app.get("/api/v1/regions")
    def regions():
        return {"zones": [{"id": z, **info} for z, info in advisor.zones.items()], "notes": advisor.zone_notes,
                "source": advisor.cite([advisor.zone_source])[0], "sources": advisor.cite(list(advisor.sources)),
                "rules": advisor.rules, "rules_version": advisor.rules_version}

    dist = ROOT / "frontend" / "dist"
    if dist.exists():
        app.mount("/", StaticFiles(directory=dist, html=True), name="web")
    return app


def _invalid(field: str, message: str) -> HTTPException:
    return HTTPException(422, [{"type": "value_error", "loc": ["body", field], "msg": message}])


app = create_app()
