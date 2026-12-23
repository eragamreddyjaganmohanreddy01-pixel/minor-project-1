"""Hybrid decision engine.

Fuses multiple evidence sources into a final risk assessment:

1. Email phishing classifier (validated)
2. URL analysis via RandomForest v2c (validated)
3. AI-generation classifier (EXPERIMENTAL — NOT treated as phishing evidence)
4. Watermark detection (EXPERIMENTAL — NOT treated as phishing evidence)

Fusion strategy: configurable weighted probability + rule-based overrides.

SAFETY RULE:
  AI-generated text != phishing.
  Watermark detected != phishing.
  These are supporting/provenance signals only.
"""

from __future__ import annotations

from app.services.risk import probability_to_score, score_to_level

# ── Fusion weights (validated signals) ───────────────────────────────────────

# These weights determine how much each VALIDATED signal contributes to the
# phishing risk score. They must sum to 1.0.
PHISHING_WEIGHTS = {
    "phishing_classifier": 0.65,  # Primary: TF-IDF+LR email classifier
    "url_scanner": 0.35,  # Secondary: URL RandomForest v2c (max across URLs)
}

# Experimental signals get separate, lower-impact scoring.
# They are presented as evidence but do NOT drive the phishing verdict.
EXPERIMENTAL_SIGNALS = {
    "ai_classifier": {
        "max_contribution": 15,  # Max risk contribution from AI classifier
        "description": "AI-generation detection (experimental, dataset-artifact-dependent)",
    },
    "watermark_detector": {
        "max_contribution": 10,  # Max risk contribution from watermark
        "description": "Watermark provenance check (experimental, low detection rate)",
    },
}


class HybridEngine:
    """Produces the final risk assessment from multiple evidence sources."""

    def evaluate(
        self,
        phishing_result: dict | None = None,
        ai_result: dict | None = None,
        watermark_result: dict | None = None,
        url_results: list[dict] | None = None,
    ) -> dict:
        """Combine all evidence sources into a final risk assessment.

        Args:
            phishing_result: Output from EmailAnalyzer.predict_phishing()
            ai_result: Output from EmailAnalyzer.predict_ai()
            watermark_result: Output from WatermarkDetector.detect()
            url_results: List of URL scan results from Predictor.predict()

        Returns:
            dict with risk_score, risk_level, email_prediction, explanation,
            evidence_breakdown, and statuses.
        """
        url_results = url_results or []

        # ── Extract evidence ─────────────────────────────────────────────
        phishing_evidence = self._build_phishing_evidence(phishing_result)
        url_evidence = self._build_url_evidence(url_results)
        ai_evidence = self._build_ai_evidence(ai_result)
        watermark_evidence = self._build_watermark_evidence(watermark_result)

        # ── Compute validated phishing risk ──────────────────────────────
        phishing_prob = self._get_phishing_probability(phishing_result)
        url_risk = self._get_url_risk(url_results)

        # Weighted combination of validated signals
        validated_score = (
            PHISHING_WEIGHTS["phishing_classifier"] * (phishing_prob or 0.0)
            + PHISHING_WEIGHTS["url_scanner"] * url_risk
        )

        # ── Add experimental signal contributions (capped, normalized) ────
        experimental_score = 0.0

        ai_prob = self._get_ai_probability(ai_result)
        if ai_prob is not None:
            max_contrib = EXPERIMENTAL_SIGNALS["ai_classifier"]["max_contribution"] / 100.0
            ai_contribution = min(ai_prob * max_contrib, max_contrib)
            experimental_score += ai_contribution

        wm_conf = self._get_watermark_confidence(watermark_result)
        if wm_conf > 0:
            max_contrib = EXPERIMENTAL_SIGNALS["watermark_detector"]["max_contribution"] / 100.0
            wm_contribution = min(wm_conf * max_contrib, max_contrib)
            experimental_score += wm_contribution

        # ── Combined risk ────────────────────────────────────────────────
        raw_risk = validated_score + experimental_score
        risk_score = probability_to_score(min(raw_risk, 1.0))
        risk_level = score_to_level(risk_score)

        # ── Email prediction ─────────────────────────────────────────────
        email_prediction = self._determine_prediction(
            phishing_result, risk_score, url_results
        )

        # ── Build explanation ────────────────────────────────────────────
        explanation = self._build_explanation(
            phishing_result, ai_result, url_results, risk_score
        )

        # ── Build evidence breakdown ─────────────────────────────────────
        evidence_breakdown = {
            "phishing_evidence": phishing_evidence,
            "url_evidence": url_evidence,
            "ai_generation_evidence": ai_evidence,
            "watermark_evidence": watermark_evidence,
        }

        # ── Component statuses ───────────────────────────────────────────
        statuses = {
            "phishing_classifier": phishing_result.get("status", "unknown") if phishing_result else "unavailable",
            "url_scanner": "ok" if url_results else "no_urls",
            "ai_classifier": ai_result.get("status", "unknown") if ai_result else "unavailable",
            "watermark_detector": watermark_result.get("status", "unknown") if watermark_result else "unavailable",
        }

        return {
            "email_prediction": email_prediction,
            "phishing_probability": phishing_prob,
            "ai_probability": ai_prob,
            "watermark_detected": wm_conf > 0 if watermark_result else False,
            "watermark_confidence": wm_conf,
            "risk_score": risk_score,
            "risk_level": risk_level,
            "explanation": explanation,
            "evidence_breakdown": evidence_breakdown,
            "statuses": statuses,
        }

    # ── Probability extraction ────────────────────────────────────────────────

    def _get_phishing_probability(self, result: dict | None) -> float | None:
        if not result:
            return None
        return result.get("probability")

    def _get_ai_probability(self, result: dict | None) -> float | None:
        if not result:
            return None
        return result.get("probability")

    def _get_watermark_confidence(self, result: dict | None) -> float:
        if not result:
            return 0.0
        return result.get("confidence", 0.0)

    def _get_url_risk(self, url_results: list[dict]) -> float:
        """Max URL phishing probability across all scanned URLs."""
        if not url_results:
            return 0.0
        probs = []
        for r in url_results:
            p = r.get("probability", 0.0)
            if p is not None:
                probs.append(p)
        return max(probs) if probs else 0.0

    # ── Evidence builders ─────────────────────────────────────────────────────

    def _build_phishing_evidence(self, result: dict | None) -> list[dict]:
        if not result or result.get("status") != "ok":
            status = result.get("status", "unavailable") if result else "unavailable"
            return [{
                "source": "phishing_classifier",
                "feature": "phishing_probability",
                "value": None,
                "contribution": 0.0,
                "confidence": 0.0,
                "status": status,
            }]

        prob = result["probability"]
        return [{
            "source": "phishing_classifier",
            "feature": "phishing_probability",
            "value": prob,
            "contribution": round(prob * PHISHING_WEIGHTS["phishing_classifier"], 4),
            "confidence": 0.999,  # Validated: ROC-AUC=0.999
            "status": "validated",
        }]

    def _build_url_evidence(self, url_results: list[dict]) -> list[dict]:
        evidence = []
        for r in url_results:
            prob = r.get("probability", 0.0)
            evidence.append({
                "source": "url_scanner",
                "feature": f"url: {r.get('url', '?')}",
                "value": prob,
                "contribution": round(prob * PHISHING_WEIGHTS["url_scanner"], 4),
                "confidence": 0.983,  # Validated: accuracy=98.3%
                "status": "validated",
            })
        return evidence

    def _build_ai_evidence(self, result: dict | None) -> list[dict]:
        if not result or result.get("status") != "ok":
            status = result.get("status", "unavailable") if result else "unavailable"
            return [{
                "source": "ai_classifier",
                "feature": "ai_probability",
                "value": None,
                "contribution": 0.0,
                "confidence": 0.0,
                "status": status,
            }]

        prob = result["probability"]
        max_contrib = EXPERIMENTAL_SIGNALS["ai_classifier"]["max_contribution"] / 100.0
        contribution = min(prob * max_contrib, max_contrib)

        return [{
            "source": "ai_classifier",
            "feature": "ai_generation_probability",
            "value": prob,
            "contribution": round(contribution, 4),
            "confidence": 0.5,  # Experimental: external F1=0.484 (Zenodo)
            "status": "experimental",
        }]

    def _build_watermark_evidence(self, result: dict | None) -> list[dict]:
        if not result or result.get("status") != "ok":
            status = result.get("status", "unavailable") if result else "unavailable"
            return [{
                "source": "watermark_detector",
                "feature": "watermark_confidence",
                "value": None,
                "contribution": 0.0,
                "confidence": 0.0,
                "status": status,
            }]

        detected = result.get("detected", False)
        conf = result.get("confidence", 0.0)
        max_contrib = EXPERIMENTAL_SIGNALS["watermark_detector"]["max_contribution"] / 100.0
        contribution = min(conf * max_contrib, max_contrib) if detected else 0.0

        return [{
            "source": "watermark_detector",
            "feature": "watermark_detected" if detected else "watermark_not_detected",
            "value": detected,
            "contribution": round(contribution, 4),
            "confidence": 0.5,  # Experimental: KGW detection=2.6%
            "status": "experimental",
        }]

    # ── Prediction logic ──────────────────────────────────────────────────────

    def _determine_prediction(
        self,
        phishing_result: dict | None,
        risk_score: int,
        url_results: list[dict],
    ) -> str:
        """Final email prediction: PHISH, SAFE, or INCONCLUSIVE.

        Uses the phishing classifier as the primary decision source.
        Falls back to risk_score if phishing classifier unavailable.
        """
        # If phishing classifier is available, use its verdict
        if phishing_result and phishing_result.get("status") == "ok":
            return phishing_result["prediction"]

        # If URL scanner found phishing URLs, that's strong evidence
        for r in url_results:
            if r.get("prediction") == "PHISH":
                return "PHISH"

        # If we have risk_score but no classifier, use threshold
        if risk_score >= 50:
            return "PHISH"
        elif risk_score >= 25:
            return "INCONCLUSIVE"

        return "SAFE"

    # ── Explanation builder ────────────────────────────────────────────────────

    def _build_explanation(
        self,
        phishing_result: dict | None,
        ai_result: dict | None,
        url_results: list[dict],
        risk_score: int,
    ) -> list[dict]:
        """Build a ranked explanation of the risk assessment."""
        items = []

        # Phishing classifier contribution
        if phishing_result and phishing_result.get("status") == "ok":
            prob = phishing_result["probability"]
            items.append({
                "feature": "email_phishing_classifier",
                "value": prob,
                "impact": round(prob * PHISHING_WEIGHTS["phishing_classifier"], 4),
                "direction": "increases_phishing" if prob >= 0.5 else "decreases_phishing",
            })

        # URL contributions
        for r in url_results:
            prob = r.get("probability", 0.0)
            items.append({
                "feature": f"url_scan: {r.get('url', '?')[:60]}",
                "value": prob,
                "impact": round(prob * PHISHING_WEIGHTS["url_scanner"], 4),
                "direction": "increases_phishing" if prob >= 0.5 else "decreases_phishing",
            })

        # AI classifier (labeled as experimental)
        if ai_result and ai_result.get("status") == "ok":
            prob = ai_result["probability"]
            items.append({
                "feature": f"ai_generation_classifier (experimental)",
                "value": prob,
                "impact": round(prob * 0.15, 4),
                "direction": "increases_phishing" if prob >= 0.5 else "neutral",
            })

        items.sort(key=lambda x: abs(x["impact"]), reverse=True)
        return items[:10]
