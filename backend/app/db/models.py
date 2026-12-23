"""Data-layer model for a stored scan record."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ScanRecord:
    """A single scan row loaded from (or ready to write to) the database."""

    id: int | None
    url: str
    prediction: str
    probability: float
    risk_score: int
    risk_level: str
    model_name: str | None
    model_version: str | None
    explanation: list[dict[str, Any]] = field(default_factory=list)
    features: dict[str, float] = field(default_factory=dict)
    created_at: str = ""
