"""Input and output models for the local checker API."""
from typing import Literal

from pydantic import BaseModel, ConfigDict


class CheckRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    url: str


class ErrorResponse(BaseModel):
    detail: str


class CheckResponse(BaseModel):
    normalized_url: str
    hostname: str
    verdict: Literal['legitimate', 'phishing', 'inconclusive']
    model_name: str
    synthetic: bool
    limitation: str
    reason: str | None
