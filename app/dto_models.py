"""HTTP contract for the demo API as pydantic v2 models.

Pure data definitions: no retrieval logic and no imports from ``vi``. This module is
the single source of truth for ``ui-contract/openapi.json`` and the mock responses.
All times are seconds (floats) unless a field name says otherwise.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Finite = Annotated[float, Field(allow_inf_nan=False)]
Bounds = Annotated[list[Finite], Field(min_length=2, max_length=2)]
Route = Literal["spoken", "visual", "mixed", "empty"]

_TOL = 1e-6


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ErrorBody(_Model):
    code: str
    message: str
    retryable: bool


class ErrorResponse(_Model):
    error: ErrorBody


class VideoInfo(_Model):
    id: str
    title: str
    duration_s: Finite = Field(ge=0)
    has_speech: bool
    has_frames: bool
    has_captions: bool
    speech_status: str
    playback_url: str
    poster_url: str
    note: str | None = None
    example_questions: list[str] = Field(default_factory=list)


class VariantInfo(_Model):
    key: str
    label: str
    description: str
    default: bool


class VariantRef(_Model):
    key: str
    label: str


class HealthStep(_Model):
    name: str
    done: bool


class Health(_Model):
    state: Literal["warming", "ready", "error"]
    steps: list[HealthStep]
    eta_s: Finite | None = None
    default_variant: str
    modal_upload_enabled: bool
    upload_mode: Literal["off", "modal", "local"] = "off"
    message: str | None = None


class SearchRequest(_Model):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    video_id: str
    query: str = Field(min_length=1, max_length=500)
    variant: str | None = None


class Caption(_Model):
    timestamp_s: Finite = Field(ge=0)
    text: str


class FrameEvidence(_Model):
    url: str
    t_s: Finite = Field(ge=0)
    kind: Literal["matched", "nearest"]


class Diagnostics(_Model):
    confidence_raw: Finite | None = None
    standardized_score: Finite | None = None
    raw_score: Finite | None = None
    source: list[int] = Field(default_factory=list)
    evidence_bounds_s: Bounds
    playback_bounds_s: Bounds
    selection_reason: str | None = None
    bm25_contribution: Finite | None = None
    cosine: Finite | None = None
    passage_ids: list[int] | None = None
    original_bounds_s: Bounds | None = None
    anchor_timestamp_s: Finite | None = None
    corroborated: bool = False


class Result(_Model):
    rank: int = Field(ge=1)
    start_s: Finite = Field(ge=0)
    end_s: Finite
    duration_s: Finite
    modality: Literal["transcript", "frame"]
    matched_on: Literal["speech", "frames", "both"]
    band: Literal["strong", "possible", "weak"]
    band_label: str
    relative_strength: Finite = Field(ge=0, le=1)
    transcript: str | None = None
    captions: list[Caption] = Field(default_factory=list)
    frame: FrameEvidence | None = None
    why: str
    diagnostics: Diagnostics

    @model_validator(mode="after")
    def _check_times(self) -> "Result":
        if not self.end_s > self.start_s:
            raise ValueError("end_s must be greater than start_s")
        if abs(self.duration_s - (self.end_s - self.start_s)) > _TOL:
            raise ValueError("duration_s must equal end_s - start_s")
        return self


class RouteInfo(_Model):
    requested: Route
    used: Route
    note: str | None = None


class SearchResponse(_Model):
    video_id: str
    query: str
    variant: VariantRef
    route: RouteInfo
    took_ms: Finite = Field(ge=0)
    notice: str | None = None
    empty_reason: str | None = None
    timings_ms: dict[str, Finite] = Field(default_factory=dict)
    results: list[Result]

    @model_validator(mode="after")
    def _check_ranks(self) -> "SearchResponse":
        ranks = [r.rank for r in self.results]
        if ranks != list(range(1, len(ranks) + 1)):
            raise ValueError("result ranks must be contiguous starting at 1")
        return self


class UploadJob(_Model):
    job_id: str
    state: Literal["queued", "running", "ready", "failed"]
    progress: Finite = Field(ge=0, le=1)
    message: str | None = None
    video: VideoInfo | None = None


ALL_MODELS = [
    ErrorBody,
    ErrorResponse,
    VideoInfo,
    VariantInfo,
    VariantRef,
    HealthStep,
    Health,
    SearchRequest,
    Caption,
    FrameEvidence,
    Diagnostics,
    Result,
    RouteInfo,
    SearchResponse,
    UploadJob,
]

__all__ = [m.__name__ for m in ALL_MODELS] + ["ALL_MODELS"]
