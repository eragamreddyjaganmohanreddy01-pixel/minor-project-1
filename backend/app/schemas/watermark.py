"""Pydantic schemas for the Watermark Detection API."""

from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, Field


class TokenBreakdown(BaseModel):
    """Breakdown of a single token under the KGW hash partition."""
    token: str
    is_green: bool
    context: str


class WatermarkScanRequest(BaseModel):
    """Request payload for watermark analysis."""
    text: str = Field(..., description="Text payload to inspect for statistical watermark.")
    secret_key: str = Field(default="research-only-key", description="HMAC secret key used for pseudo-random partition.")
    gamma: float = Field(default=0.5, ge=0.1, le=0.9, description="Target green-list fraction (default: 0.5).")
    z_threshold: float = Field(default=3.09, description="Z-score threshold for positive detection.")


class WatermarkScanResponse(BaseModel):
    """Response payload for watermark analysis."""
    detected: bool = Field(description="Whether statistical watermark was detected at threshold.")
    confidence: float = Field(description="Detection confidence mapped from Z-score (0.0 to 1.0).")
    algorithm: Optional[str] = Field(default="kgw", description="Algorithm identifier (e.g. 'kgw' or 'dual-layer').")
    z_score: float = Field(description="One-sample Z-test score of green token frequency.")
    p_value: float = Field(description="One-sided p-value under null hypothesis H0: green_ratio = gamma.")
    green_count: int = Field(description="Count of tokens falling in the green list.")
    total_tokens: int = Field(description="Total token count analyzed.")
    green_ratio: float = Field(description="Observed green token ratio (green_count / total_tokens).")
    confidence_level: str = Field(description="Significance interval: '99.9%', '99%', '95%', '90%', or 'none'.")
    gamma: float = Field(description="Expected green ratio under null hypothesis.")
    notes: str = Field(default="", description="Diagnostic or explanatory notes.")
    tokens: list[TokenBreakdown] = Field(default_factory=list, description="Per-token green/red partition breakdown.")
    has_hash_signature: bool = Field(default=False, description="Whether zero-width character (ZWC) provenance hash was detected.")
    zwc_count: int = Field(default=0, description="Count of zero-width characters (U+200B).")
