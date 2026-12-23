"""Watermark detection service (Phase 1 scaffold).

API-facing interface for watermark provenance research in a CONTROLLED
environment only. This service will delegate to the research implementation
in the ``watermark`` package (generator/detector) once Phase 2 lands.

Design boundaries (see docs/WATERMARK_DESIGN.md):
  * purpose: provenance of emails produced by OUR OWN AI-generation pipeline
  * never designed to bypass security, hide activity, or operate covertly
"""

from __future__ import annotations

# Not selected yet -- Phase 2 experiment must pick an algorithm first.
ACTIVE_ALGORITHM: str | None = None
SUPPORTED_ALGORITHMS: list[str] = []


class WatermarkDetector:
    """Service facade for watermark embed/detect research interfaces."""

    def embed(self, text: str, metadata: dict | None = None) -> str:
        """Embed provenance metadata into generated email text (Phase 2)."""
        raise NotImplementedError(
            "Watermark embedding is Phase 2. It only applies to emails "
            "produced by our own controlled AI-generation pipeline."
        )

    def detect(self, text: str) -> dict:
        """Return {'detected': bool, 'confidence': float, 'provenance': ...}."""
        raise NotImplementedError(
            "Watermark detection is Phase 2. No algorithm has been selected."
        )

    def estimate_false_positive_rate(self, samples: list[str]) -> float:
        """Measure detection rate on non-watermarked text (Phase 2)."""
        raise NotImplementedError(
            "FP-rate estimation requires the Phase 2 detector."
        )

    def estimate_robustness(
        self, samples: list[str], perturbations: list[str]
    ) -> dict:
        """Measure detection rate after edits/perturbations (Phase 2)."""
        raise NotImplementedError(
            "Robustness testing requires the Phase 2 detector."
        )
