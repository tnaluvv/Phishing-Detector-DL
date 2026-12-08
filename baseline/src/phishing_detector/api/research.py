"""Expose only validated aggregate evidence from the configured experiment."""
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from .schemas import ErrorResponse
from ..external_report import load_external_reports
from ..research_reports import _read_json, load_research_report

router = APIRouter()


class Metrics(BaseModel):
    n_records: int
    precision: float
    recall: float
    f1: float
    accuracy: float


class HeldOutMetrics(Metrics):
    confusion_matrix: list[list[int]]
    unsupported_records: int


class CohortCounts(BaseModel):
    n_records: int
    legitimate: int
    phishing: int
    true_negatives: int
    false_positives: int
    true_positives: int
    false_negatives: int
    inconclusive_legitimate: int
    inconclusive_phishing: int
    coverage: float


class Source(BaseModel):
    source: str
    label: int
    n_records: int
    first_observed: str
    last_observed: str


class Cohort(BaseModel):
    name: str
    overall: CohortCounts
    sources: list[Source]


class SplitCounts(BaseModel):
    train: int
    validation: int
    test: int


class ResearchResponse(BaseModel):
    model_name: str
    synthetic: bool
    split_counts: SplitCounts
    validation: dict[str, Metrics]
    test: HeldOutMetrics | None
    notes: list[str]
    cohorts: list[Cohort]
    unavailable_cohorts: int


@router.get('/api/v1/research', response_model=ResearchResponse, responses={503: {'model': ErrorResponse}})
def research(request: Request):
    model_path = request.app.state.model_path
    run = request.app.state.run
    try:
        # Keep optional reports tied to the model serving predictions, even after a disk update.
        manifest = run[0] if run is not None else _read_json(model_path.parent / 'manifest.json')
        report = load_research_report(model_path, manifest=manifest)
    except (OSError, ValueError) as exc:
        raise HTTPException(503, 'Research results are unavailable for this run.') from exc
    cohorts, unavailable = load_external_reports(model_path, manifest=manifest)
    return {**report, 'cohorts': list(cohorts.values()), 'unavailable_cohorts': unavailable}
