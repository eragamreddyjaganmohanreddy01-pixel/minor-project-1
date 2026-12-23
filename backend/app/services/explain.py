"""Explain a single prediction with SHAP (tree models) or coefficients
(linear models). Always falls back to an empty list if no honest
explanation is possible.
"""

from __future__ import annotations

from typing import Any

import numpy as np


def _is_tree_model(model: Any) -> bool:
    """Detect tree-based estimators without importing a specific library."""
    if type(model).__name__.lower().startswith("xgb"):
        return True
    return hasattr(model, "tree_") or hasattr(model, "estimators_")


def _extract_tree_explanation(model: Any, X: np.ndarray) -> tuple | None:
    import shap  # delayed import keeps the app importable without shap

    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(X)

    if isinstance(shap_values, list):
        arr = np.asarray(shap_values[1] if len(shap_values) > 1 else shap_values[0])
    else:
        arr = np.asarray(shap_values)
    arr = np.array(arr, dtype=float)
    if arr.ndim == 3:
        if arr.shape[-1] in (2, 3) and arr.shape[-1] < arr.shape[-2]:
            arr = arr[..., 1] if arr.shape[-1] >= 2 else arr[..., 0]
        elif arr.shape[0] == 2:
            arr = arr[1]
        else:
            arr = arr[0]
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)

    expected = np.asarray(explainer.expected_value, dtype=float).ravel()
    base = float(expected[1] if expected.size > 1 else expected[0])
    return arr.reshape(-1), base


def _extract_linear_explanation(model: Any, X: np.ndarray) -> tuple | None:
    """Signed log-odds contribution of each feature for linear models."""
    clf = None
    scaler = None
    if hasattr(model, "named_steps"):
        clf = model.named_steps.get("clf")
        scaler = model.named_steps.get("scaler")
    elif hasattr(model, "coef_"):
        clf = model

    if clf is None or not hasattr(clf, "coef_"):
        return None

    coef = np.asarray(clf.coef_).reshape(-1)
    if len(coef) != X.shape[1]:
        return None
    intercept = float(np.asarray(clf.intercept_).reshape(-1)[0]) \
        if hasattr(clf, "intercept_") else 0.0

    row = X[0]
    if scaler is not None:
        row = scaler.transform(X)[0]
    return coef * row, intercept


def explain_prediction(
    model: Any,
    feature_values: list[float],
    feature_names: list[str],
    top_n: int = 5,
) -> list[dict]:
    """Return the top contributing features for one prediction.

    Each item: {"feature", "value", "impact", "direction"} where impact is
    a signed effect in log-odds (positive pushes toward 'phishing').
    """
    X = np.asarray(feature_values, dtype=float).reshape(1, -1)

    try:
        if _is_tree_model(model):
            contributions, base = _extract_tree_explanation(model, X)
        else:
            result = _extract_linear_explanation(model, X)
            if result is None:
                return []
            contributions, base = result
    except Exception:
        return []

    contributions = np.asarray(contributions, dtype=float).reshape(-1)
    items = []
    for name, impact, value in zip(feature_names, contributions, feature_values):
        items.append(
            {
                "feature": name,
                "value": float(value),
                "impact": float(impact),
                "direction": "increases_phishing" if impact >= 0 else "decreases_phishing",
            }
        )

    items.sort(key=lambda item: abs(item["impact"]), reverse=True)
    return items[:top_n]
