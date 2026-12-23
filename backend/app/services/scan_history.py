"""Persistence service for scan history records.

Every query is parameterized. The URL is stored as plain data only -- it is
never executed, resolved or visited by this layer.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from app.db.database import DatabaseUnavailableError, get_connection
from app.db.models import ScanRecord


def _serialize(value: Any) -> str:
    return json.dumps(value, separators=(",", ":"))


def _row_to_record(row: sqlite3.Row) -> ScanRecord:
    return ScanRecord(
        id=row["id"],
        url=row["url"],
        prediction=row["prediction"],
        probability=float(row["probability"]),
        risk_score=int(row["risk_score"]),
        risk_level=row["risk_level"],
        model_name=row["model_name"],
        model_version=row["model_version"],
        explanation=json.loads(row["explanation"]),
        features=json.loads(row["features"]),
        created_at=row["created_at"],
    )


def save_scan(
    url: str,
    result: dict[str, Any],
    model_name: str | None,
    model_version: str | None,
) -> ScanRecord:
    """Persist a completed scan result and return the stored record."""
    created_at = datetime.now(timezone.utc).isoformat()
    try:
        with get_connection() as connection:
            cursor = connection.execute(
                "INSERT INTO scans "
                "(url, prediction, probability, risk_score, risk_level, "
                " model_name, model_version, explanation, features, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    url,
                    result["prediction"],
                    float(result["probability"]),
                    int(result["risk_score"]),
                    result["risk_level"],
                    model_name,
                    model_version,
                    _serialize(result.get("explanation", [])),
                    _serialize(result.get("features", {})),
                    created_at,
                ),
            )
            scan_id = cursor.lastrowid
    except sqlite3.Error as error:
        raise DatabaseUnavailableError(str(error)) from error

    return ScanRecord(
        id=scan_id,
        url=url,
        prediction=result["prediction"],
        probability=float(result["probability"]),
        risk_score=int(result["risk_score"]),
        risk_level=result["risk_level"],
        model_name=model_name,
        model_version=model_version,
        explanation=list(result.get("explanation", [])),
        features=dict(result.get("features", {})),
        created_at=created_at,
    )


def list_scans(limit: int = 50) -> list[ScanRecord]:
    """Return recent scans, newest first, capped at ``limit``."""
    try:
        with get_connection() as connection:
            rows = connection.execute(
                "SELECT * FROM scans ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
    except sqlite3.Error as error:
        raise DatabaseUnavailableError(str(error)) from error
    return [_row_to_record(row) for row in rows]


def get_scan(scan_id: int) -> ScanRecord | None:
    """Return a single scan record by id, or None when it does not exist."""
    try:
        with get_connection() as connection:
            row = connection.execute(
                "SELECT * FROM scans WHERE id = ?", (scan_id,)
            ).fetchone()
    except sqlite3.Error as error:
        raise DatabaseUnavailableError(str(error)) from error
    return _row_to_record(row) if row is not None else None


def delete_scan(scan_id: int) -> bool:
    """Delete one scan record; return True when a row was removed."""
    try:
        with get_connection() as connection:
            cursor = connection.execute(
                "DELETE FROM scans WHERE id = ?", (scan_id,)
            )
    except sqlite3.Error as error:
        raise DatabaseUnavailableError(str(error)) from error
    return cursor.rowcount > 0
