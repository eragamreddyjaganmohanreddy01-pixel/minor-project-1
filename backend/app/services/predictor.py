"""Lazy singleton that loads the trained model artifacts from ml/models/.

If no model has been trained yet, the app still boots: prediction endpoints
answer with a clear 503 and tell the user how to train the model.
"""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from app.services.explain import explain_prediction
from app.services.risk import probability_to_score, score_to_level
from ml.features.extractor import FEATURE_NAMES, feature_vector

MODEL_DIR = Path(__file__).resolve().parents[2] / "ml" / "models"
MODEL_FILE = MODEL_DIR / "model_v2c.joblib"
FEATURES_FILE = MODEL_DIR / "model_v2c_feature_names.json"
METADATA_FILE = MODEL_DIR / "model_v2c_metadata.json"


class ModelNotLoadedError(RuntimeError):
    pass


class Predictor:
    _instance: "Predictor | None" = None

    def __init__(self) -> None:
        self.model = None
        self.feature_names: list[str] = list(FEATURE_NAMES)
        self.metadata: dict | None = None
        self.load()

    @classmethod
    def get(cls) -> "Predictor":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def load(self) -> None:
        """Load artifacts from disk. Missing artifacts leave model=None."""
        if not MODEL_FILE.exists():
            self.model = None
            self.metadata = None
            return
        self.model = joblib.load(MODEL_FILE)
        if FEATURES_FILE.exists():
            self.feature_names = json.loads(FEATURES_FILE.read_text(encoding="utf-8"))
        if METADATA_FILE.exists():
            self.metadata = json.loads(METADATA_FILE.read_text(encoding="utf-8"))

    @property
    def is_loaded(self) -> bool:
        return self.model is not None

    @property
    def model_name(self) -> str | None:
        if self.metadata:
            return self.metadata.get("model_name")
        return None

    def predict(self, url: str) -> dict:
        if not self.is_loaded:
            raise ModelNotLoadedError(
                "No trained model found. Run `python -m ml.training.train` "
                "from the backend directory first (see ml/data/README.md)."
            )

        values = feature_vector(url)
        X = pd.DataFrame([values], columns=self.feature_names)

        proba = self.model.predict_proba(X)
        if proba.shape[1] == 1:
            positive_probability = float(proba[0, 0])
        else:
            positive_class = 1
            if self.metadata:
                positive_class = self.metadata.get("class_mapping", {}).get(
                    "phishing", 1
                )
            positive_probability = float(proba[0, int(positive_class)])

        prediction = "PHISH" if positive_probability >= 0.5 else "SAFE"
        risk_score = probability_to_score(positive_probability)
        risk_level = score_to_level(risk_score)

        explanation = explain_prediction(
            self.model, values, self.feature_names
        )

        return {
            "prediction": prediction,
            "probability": round(positive_probability, 6),
            "risk_score": risk_score,
            "risk_level": risk_level,
            "features": {name: float(value) for name, value in zip(self.feature_names, values)},
            "explanation": explanation,
        }
