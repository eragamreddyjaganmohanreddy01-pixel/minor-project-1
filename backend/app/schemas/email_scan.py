"""Pydantic schemas for the email scanning API.

Defines request/response models for POST /api/email/scan including
evidence breakdown with per-source confidence and status labels.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.scan import ExplanationItem


class EmailScanRequest(BaseModel):
    """Request body for POST /api/email/scan.

    No mailbox access, no credentials, no external services. The caller
    submits the email text they already have plus any URLs found in it.
    """

    subject: str = Field(default="", description="Email subject line.")
    sender: str = Field(default="", description="Sender address string.")
    body: str = Field(default="", description="Plain-text email body.")
    urls: list[str] = Field(
        default_factory=list,
        description="URL strings found in the email (never fetched).",
    )


class EvidenceItem(BaseModel):
    """One evidence item from a specific analysis source."""

    source: str = Field(
        description="Analysis source: 'phishing_classifier', 'url_scanner', "
        "'ai_classifier', or 'watermark_detector'."
    )
    feature: str = Field(
        description="The signal or feature observed."
    )
    value: float | str | bool | None = Field(
        description="The raw value of this signal."
    )
    contribution: float = Field(
        description="Signed contribution to overall risk. "
        "Positive = increases risk, negative = decreases risk."
    )
    confidence: float = Field(
        description="Confidence in this specific signal (0.0 to 1.0)."
    )
    status: str = Field(
        description="'validated', 'experimental', 'unavailable', or 'error'."
    )


class URLScanResult(BaseModel):
    """One per-URL result, produced by the existing URL analysis engine."""

    url: str
    prediction: str
    probability: float
    risk_score: int
    risk_level: str
    explanation: list[ExplanationItem] = Field(default_factory=list)


class WatermarkResult(BaseModel):
    """Watermark provenance check result (experimental)."""

    detected: bool
    confidence: float
    algorithm: str | None = None
    provenance: dict | None = Field(
        default=None,
        description="Provenance metadata recovered from the watermark, if any.",
    )


class EvidenceBreakdown(BaseModel):
    """Structured breakdown of all evidence sources."""

    phishing_evidence: list[EvidenceItem] = Field(
        default_factory=list,
        description="Evidence from the email phishing classifier (validated)."
    )
    url_evidence: list[EvidenceItem] = Field(
        default_factory=list,
        description="Evidence from URL analysis (validated)."
    )
    ai_generation_evidence: list[EvidenceItem] = Field(
        default_factory=list,
        description="Evidence from the AI-generation classifier (EXPERIMENTAL). "
        "AI-generated text is NOT equivalent to phishing."
    )
    watermark_evidence: list[EvidenceItem] = Field(
        default_factory=list,
        description="Evidence from watermark detection (EXPERIMENTAL). "
        "Watermark presence indicates provenance, not phishing."
    )


class EmailScanResponse(BaseModel):
    """Response body for POST /api/email/scan."""

    email_prediction: str = Field(
        description="Final verdict: PHISH, SAFE, or INCONCLUSIVE."
    )
    phishing_probability: float | None = Field(
        description="Phishing classifier probability (0-1). Null if model unavailable."
    )
    ai_probability: float | None = Field(
        description="AI-generation probability (0-1, EXPERIMENTAL). "
        "Null if model unavailable."
    )
    watermark_detected: bool = Field(
        default=False,
        description="Whether a controlled watermark was detected (EXPERIMENTAL)."
    )
    watermark_confidence: float = Field(
        default=0.0,
        description="Watermark detection confidence (EXPERIMENTAL)."
    )
    url_results: list[URLScanResult] = Field(
        default_factory=list,
        description="Results from the existing URL analysis engine."
    )
    risk_score: int = Field(
        description="Overall risk score (0-100)."
    )
    risk_level: str = Field(
        description="Risk level: LOW, MEDIUM, HIGH, or CRITICAL."
    )
    explanation: list[ExplanationItem] = Field(
        default_factory=list,
        description="Top contributing factors for the risk score."
    )
    evidence_breakdown: EvidenceBreakdown = Field(
        description="Per-source evidence with confidence and status labels."
    )
    statuses: dict[str, str] = Field(
        default_factory=dict,
        description="Status of each component: 'ok', 'unavailable', 'error', etc."
    )
