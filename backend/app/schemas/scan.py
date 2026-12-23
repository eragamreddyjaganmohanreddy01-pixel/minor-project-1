"""Pydantic request/response schemas for the scan API."""

from __future__ import annotations

from pydantic import BaseModel


class ScanRequest(BaseModel):
    url: str


class ExplanationItem(BaseModel):
    feature: str
    value: float
    impact: float
    direction: str


class ScanResponse(BaseModel):
    prediction: str
    probability: float
    risk_score: int
    risk_level: str
    features: dict
    explanation: list[ExplanationItem]


class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    model_name: str | None = None


class ScanHistoryItem(BaseModel):
    """Lightweight history row (list view -- no features/explanation)."""

    id: int
    url: str
    prediction: str
    probability: float
    risk_score: int
    risk_level: str
    model_name: str | None = None
    model_version: str | None = None
    created_at: str


class ScanHistoryList(BaseModel):
    scans: list[ScanHistoryItem]
    count: int


class ScanHistoryDetail(ScanHistoryItem):
    """Full history row including the stored feature vector and explanation."""

    features: dict
    explanation: list[ExplanationItem]
