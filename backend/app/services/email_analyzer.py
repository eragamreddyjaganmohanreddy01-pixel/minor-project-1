"""Email analysis service.

Loads the trained phishing classifier and AI classifier v2, runs inference
on raw email text. Returns structured results for the hybrid engine.

No fabricated predictions. If a model is missing, the corresponding
field is set to None with status='unavailable'.
"""

from __future__ import annotations

import re
import sys
import warnings
from pathlib import Path

import joblib
import numpy as np

warnings.filterwarnings("ignore")

_ML_DIR = Path(__file__).resolve().parents[2] / "ml" / "email" / "models"

_PHISHING_MODEL_PATH = _ML_DIR / "phishing_model.joblib"
_AI_V2_MODEL_PATH = _ML_DIR / "ai_model_v2.joblib"
_PHISHING_METADATA_PATH = _ML_DIR / "phishing_metadata.json"
_AI_V2_METADATA_PATH = _ML_DIR / "ai_model_v2_metadata.json"


class EmailAnalyzer:
    """Loads email ML models and runs inference on raw email text."""

    _instance: EmailAnalyzer | None = None

    def __init__(self) -> None:
        self._phishing_model = None
        self._phishing_metadata = None
        self._ai_model = None
        self._ai_metadata = None
        self._load_models()

    @classmethod
    def get(cls) -> EmailAnalyzer:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _load_models(self) -> None:
        if _PHISHING_MODEL_PATH.exists():
            try:
                self._phishing_model = joblib.load(_PHISHING_MODEL_PATH)
            except Exception:
                self._phishing_model = None
        if _PHISHING_METADATA_PATH.exists():
            try:
                import json
                self._phishing_metadata = json.loads(
                    _PHISHING_METADATA_PATH.read_text(encoding="utf-8")
                )
            except Exception:
                self._phishing_metadata = None
        if _AI_V2_MODEL_PATH.exists():
            try:
                self._ai_model = joblib.load(_AI_V2_MODEL_PATH)
            except Exception:
                self._ai_model = None
        if _AI_V2_METADATA_PATH.exists():
            try:
                import json
                self._ai_metadata = json.loads(
                    _AI_V2_METADATA_PATH.read_text(encoding="utf-8")
                )
            except Exception:
                self._ai_metadata = None

    @property
    def phishing_loaded(self) -> bool:
        return self._phishing_model is not None

    @property
    def ai_loaded(self) -> bool:
        return self._ai_model is not None

    def _normalize_for_ai(self, text: str) -> str:
        """Artifact normalization for AI classifier v2."""
        if not text:
            return ""
        text = re.sub(r"https?://\S+", "[URL]", text)
        text = re.sub(r"\S+@\S+\.\S+", "[EMAIL]", text)
        text = re.sub(r"\S*\.research\.invalid\S*", "", text)
        text = re.sub(
            r"(?:January|February|March|April|May|June|July|August|September|"
            r"October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
            r"\s+\d{1,2},?\s*\d{4}", "[DATE]", text
        )
        text = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", "[DATE]", text)
        text = re.sub(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b", "[DATE]", text)
        text = re.sub(r"\b20[0-3]\d\b", "[YEAR]", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def predict_phishing(self, body: str) -> dict:
        """Run the phishing classifier on email body text.

        Returns dict with probability, prediction, and status.
        """
        if not self.phishing_loaded:
            return {
                "probability": None,
                "prediction": None,
                "status": "unavailable",
                "model_type": None,
            }

        try:
            model_obj = self._phishing_model
            if isinstance(model_obj, dict):
                model = model_obj["model"]
                vectorizer = model_obj.get("vectorizer")
            else:
                model = model_obj
                vectorizer = None

            if vectorizer is not None:
                X = vectorizer.transform([body])
            else:
                return {
                    "probability": None,
                    "prediction": None,
                    "status": "error",
                    "model_type": None,
                }

            proba = model.predict_proba(X)
            if proba.shape[1] >= 2:
                phishing_prob = float(proba[0, 1])
            else:
                phishing_prob = float(proba[0, 0])

            prediction = "PHISH" if phishing_prob >= 0.5 else "SAFE"
            model_type = self._phishing_metadata.get("model_type", "unknown") if self._phishing_metadata else "unknown"

            return {
                "probability": round(phishing_prob, 6),
                "prediction": prediction,
                "status": "ok",
                "model_type": model_type,
            }
        except Exception as e:
            return {
                "probability": None,
                "prediction": None,
                "status": f"error: {type(e).__name__}",
                "model_type": None,
            }

    def predict_ai(self, body: str) -> dict:
        """Run the AI classifier v2 on email body text.

        Returns dict with probability, prediction, and status.
        AI classifier is EXPERIMENTAL — do not treat as validated.
        """
        if not self.ai_loaded:
            return {
                "probability": None,
                "prediction": None,
                "status": "unavailable",
                "model_type": None,
                "validation_status": "experimental",
            }

        try:
            model_obj = self._ai_model
            model = model_obj["model"]
            vectorizer = model_obj.get("vectorizer")

            normalized = self._normalize_for_ai(body)

            if vectorizer is not None:
                X = vectorizer.transform([normalized])
            else:
                return {
                    "probability": None,
                    "prediction": None,
                    "status": "error",
                    "model_type": None,
                    "validation_status": "experimental",
                }

            proba = model.predict_proba(X)
            if proba.shape[1] >= 2:
                ai_prob = float(proba[0, 1])
            else:
                ai_prob = float(proba[0, 0])

            prediction = "AI_GENERATED" if ai_prob >= 0.5 else "HUMAN_WRITTEN"
            model_type = self._ai_metadata.get("model_type", "unknown") if self._ai_metadata else "unknown"

            return {
                "probability": round(ai_prob, 6),
                "prediction": prediction,
                "status": "ok",
                "model_type": model_type,
                "validation_status": "experimental",
            }
        except Exception as e:
            return {
                "probability": None,
                "prediction": None,
                "status": f"error: {type(e).__name__}",
                "model_type": None,
                "validation_status": "experimental",
            }
