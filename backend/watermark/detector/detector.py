"""KGW-inspired watermark detector with Z-test scoring.

Reference: Kirchenbauer et al., "A Watermark for Large Language Models" (ICML 2023)
"""
from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass

_TOKEN_RE = re.compile(r"[a-zA-Z0-9]+(?:'[a-z]+)?")


def _hash_fn(text: str, salt: str = "") -> int:
    h = hashlib.sha256(f"{salt}:{text}".encode("utf-8")).hexdigest()
    return int(h[:8], 16)


def _vocab_partition(secret_key: str, context: str, vocab: list[str],
                     gamma: float = 0.5) -> tuple[set[str], set[str]]:
    seed = _hash_fn(context, secret_key)
    green_size = max(1, int(len(vocab) * gamma))
    indexed = [(i, w) for i, w in enumerate(vocab)]
    indexed.sort(key=lambda x: (_hash_fn(x[1], str(seed + x[0])), x[0]))
    green = {w for _, w in indexed[:green_size]}
    red = {w for _, w in indexed[green_size:]}
    return green, red


def _normal_cdf(x: float) -> float:
    """Standard normal CDF approximation (Abramowitz & Stegun)."""
    import math
    a1, a2, a3, a4, a5 = 0.254829592, -0.284496736, 1.421413741, -1.453152027, 1.061405429
    p = 0.3275911
    sign = 1 if x >= 0 else -1
    x = abs(x) / math.sqrt(2)
    t = 1.0 / (1.0 + p * x)
    y = 1.0 - (((((a5 * t + a4) * t) + a3) * t + a2) * t + a1) * t * math.exp(-x * x)
    return 0.5 * (1.0 + sign * y)


@dataclass
class WatermarkDetection:
    """Result of watermark detection."""
    detected: bool
    confidence: float  # 0..1, mapped from Z-score
    algorithm: str | None
    provenance: dict | None
    z_score: float
    p_value: float
    green_count: int
    total_tokens: int
    green_ratio: float
    confidence_level: str
    gamma: float
    notes: str = ""


class WatermarkDetector:
    """KGW-inspired watermark detector using Z-test scoring.

    The detector partitions the vocabulary into green/red lists using the same
    secret key and context window as the embedder, then performs a one-sample
    Z-test on the fraction of green-list tokens.
    """

    def __init__(self, secret_key: str, gamma: float = 0.5,
                 context_window: int = 1):
        self.secret_key = secret_key
        self.gamma = gamma
        self.context_window = context_window

    def detect(self, text: str) -> WatermarkDetection:
        """Detect watermark in text using Z-test.

        Returns WatermarkDetection with Z-score, p-value, and confidence level.
        """
        tokens = _TOKEN_RE.findall(text)
        if len(tokens) < 10:
            return WatermarkDetection(
                detected=False, confidence=0.0, algorithm=None, provenance=None,
                z_score=0.0, p_value=1.0, green_count=0, total_tokens=len(tokens),
                green_ratio=0.0, confidence_level="none", gamma=self.gamma,
                notes="Text too short for reliable detection (<10 tokens)",
            )

        unique_tokens = sorted(set(t.lower() for t in tokens))
        green_count = 0

        for pos in range(len(tokens)):
            context = self._get_context(tokens, pos)
            green, _ = _vocab_partition(self.secret_key, context, unique_tokens, self.gamma)
            if tokens[pos].lower() in green:
                green_count += 1

        n = len(tokens)
        green_ratio = green_count / n

        expected = self.gamma
        variance = self.gamma * (1 - self.gamma) / n
        if variance <= 0:
            return WatermarkDetection(
                detected=False, confidence=0.0, algorithm=None, provenance=None,
                z_score=0.0, p_value=1.0, green_count=green_count, total_tokens=n,
                green_ratio=green_ratio, confidence_level="none", gamma=self.gamma,
                notes="Zero variance",
            )

        z_score = (green_ratio - expected) / math.sqrt(variance)
        p_value = 1.0 - _normal_cdf(z_score)

        detected, confidence_level, confidence = self._classify(z_score, p_value)

        return WatermarkDetection(
            detected=detected,
            confidence=confidence,
            algorithm="kgw" if detected else None,
            provenance=None,
            z_score=round(z_score, 4),
            p_value=round(p_value, 8),
            green_count=green_count,
            total_tokens=n,
            green_ratio=round(green_ratio, 4),
            confidence_level=confidence_level,
            gamma=self.gamma,
        )

    def _get_context(self, tokens: list[str], position: int) -> str:
        start = max(0, position - self.context_window)
        return " ".join(t.lower() for t in tokens[start:position])

    @staticmethod
    def _classify(z_score: float, p_value: float) -> tuple[bool, str, float]:
        if z_score > 3.09:
            return True, "99.9%", 0.999
        elif z_score > 2.58:
            return True, "99%", 0.99
        elif z_score > 1.96:
            return True, "95%", 0.95
        elif z_score > 1.64:
            return False, "90%", 0.90
        else:
            return False, "none", 0.0

    def estimate_false_positive_rate(self, samples: list[str]) -> float:
        """Proportion of non-watermarked samples falsely flagged."""
        fp_count = 0
        for text in samples:
            det = self.detect(text)
            if det.detected:
                fp_count += 1
        return fp_count / max(len(samples), 1)

    def estimate_robustness(self, samples: list[str],
                            perturbations: list[str]) -> dict:
        """Detection rate per perturbation type."""
        results = {}
        for pert in perturbations:
            detected = 0
            for text in samples:
                # Apply perturbation (placeholder — actual perturbation applied externally)
                det = self.detect(text)
                if det.detected:
                    detected += 1
            results[pert] = {
                "tested": len(samples),
                "detected": detected,
                "rate": round(detected / max(len(samples), 1), 4),
            }
        return results
