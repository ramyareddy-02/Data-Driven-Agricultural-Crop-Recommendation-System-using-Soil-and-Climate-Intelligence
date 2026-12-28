"""Request and response models for the public API."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Zone = Literal["northern", "central", "southern"]
Landscape = Literal["plains", "plateau"]
Season = Literal["kharif", "rabi", "summer"]
Irrigation = Literal["rainfed", "limited", "assured"]


class RecommendRequest(BaseModel):
    """Physical limits only. The service also abstains when values are far outside the training data."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    N: float = Field(ge=0, le=1000, description="Nitrogen, in the dataset's own unspecified scale")
    P: float = Field(ge=0, le=1000, description="Phosphorus, in the dataset's own unspecified scale")
    K: float = Field(ge=0, le=1000, description="Potassium, in the dataset's own unspecified scale")
    temperature: float = Field(ge=-10, le=60, description="Air temperature, degrees Celsius")
    humidity: float = Field(ge=0, le=100, description="Relative humidity, percent")
    ph: float = Field(ge=0, le=14, description="Soil pH")
    rainfall: float = Field(ge=0, le=5000, description="Rainfall in mm; the dataset gives no time window")
    zone: Zone | None = None
    landscape: Landscape | None = None
    district: str | None = Field(default=None, max_length=60)
    season: Season | None = None
    irrigation: Irrigation | None = None


class FeatureComparison(BaseModel):
    feature: str
    name: str
    value: float
    p05: float
    median: float
    p95: float
    position: Literal["below", "within", "above"]


class Candidate(BaseModel):
    rank: int
    crop: str
    name: str
    probability: float = Field(ge=0, le=1)
    weak: bool
    feature_comparison: list[FeatureComparison]
    profile: dict


class Warning(BaseModel):
    code: str
    feature: str | None
    message: str


class Effect(BaseModel):
    feature: str
    name: str
    value: float
    replaced_with: float
    probability_change: float


class Explanation(BaseModel):
    method: str
    effects: list[Effect]


class Sensitivity(BaseModel):
    method: str
    same_first_crop: float
    same_three_crops: float


class Source(BaseModel):
    id: str
    title: str
    publisher: str
    url: str


class Advisory(BaseModel):
    rule_id: str
    rule_version: str
    category: str
    scope: Literal["field", "crop"]
    crop: str | None
    title: str
    guidance: str
    triggered_by: dict[str, str]
    sources: list[Source]


class RecommendResponse(BaseModel):
    generated_at: str
    inputs: RecommendRequest
    candidates: list[Candidate] = Field(min_length=3, max_length=3)
    warnings: list[Warning]
    reliability: str
    explanation: Explanation
    sensitivity: Sensitivity
    advisories: list[Advisory]
    advisory_note: str
    model: dict
    rules_version: str
    attribution: list[str]
    disclaimer: str
