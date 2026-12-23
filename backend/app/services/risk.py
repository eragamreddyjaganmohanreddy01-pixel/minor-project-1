"""Transparent risk score built from the model probability.

risk_score: integer 0-100 (probability scaled up, half-up rounding).
risk_level: LOW (0-24) | MEDIUM (25-49) | HIGH (50-74) | CRITICAL (75-100).
"""

from __future__ import annotations

LOW = "LOW"
MEDIUM = "MEDIUM"
HIGH = "HIGH"
CRITICAL = "CRITICAL"


def probability_to_score(probability: float) -> int:
    """Scale a probability in [0, 1] to an integer score in [0, 100]."""
    p = max(0.0, min(1.0, float(probability)))
    return int(p * 100 + 0.5)


def score_to_level(score: int) -> str:
    """Map a score to its risk band."""
    if score <= 24:
        return LOW
    if score <= 49:
        return MEDIUM
    if score <= 74:
        return HIGH
    return CRITICAL
