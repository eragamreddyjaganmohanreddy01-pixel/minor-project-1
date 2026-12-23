"""API routes: health, scan (with persistence) and scan history."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Response

from app.db.database import DatabaseUnavailableError
from app.schemas.email_scan import (
    EmailScanRequest,
    EmailScanResponse,
    EvidenceBreakdown,
    EvidenceItem,
    URLScanResult,
    WatermarkResult,
)
from app.schemas.watermark import (
    TokenBreakdown,
    WatermarkScanRequest,
    WatermarkScanResponse,
)
from app.schemas.scan import (
    HealthResponse,
    ScanHistoryDetail,
    ScanHistoryItem,
    ScanHistoryList,
    ScanRequest,
    ScanResponse,
)
from app.services import scan_history
from app.services.hybrid_engine import HybridEngine
from app.services.predictor import ModelNotLoadedError, Predictor
from app.services.validation import InvalidURLError, validate_url

router = APIRouter(prefix="/api")

DEFAULT_HISTORY_LIMIT = 50
MAX_HISTORY_LIMIT = 100
_HISTORY_UNAVAILABLE = (
    "The scan history database is currently unavailable. "
    "Please try again shortly."
)


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    predictor = Predictor.get()
    return HealthResponse(
        status="ok",
        model_loaded=predictor.is_loaded,
        model_name=predictor.model_name,
    )


@router.post("/scan", response_model=ScanResponse)
def scan(request: ScanRequest) -> ScanResponse:
    try:
        url = validate_url(request.url)
    except InvalidURLError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    try:
        result = Predictor.get().predict(url)
    except ModelNotLoadedError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    metadata = Predictor.get().metadata or {}
    try:
        scan_history.save_scan(
            url,
            result,
            model_name=metadata.get("model_name"),
            model_version=metadata.get("artifact_prefix"),
        )
    except DatabaseUnavailableError as error:
        raise HTTPException(status_code=503, detail=_HISTORY_UNAVAILABLE) from error

    return ScanResponse(**result)


def _history_error(error: DatabaseUnavailableError) -> HTTPException:
    return HTTPException(status_code=503, detail=_HISTORY_UNAVAILABLE)


@router.get("/history", response_model=ScanHistoryList)
def history(
    limit: int = Query(DEFAULT_HISTORY_LIMIT, ge=1),
) -> ScanHistoryList:
    """Return recent scans, newest first. Default limit 50, max 100."""
    limit = min(limit, MAX_HISTORY_LIMIT)
    try:
        records = scan_history.list_scans(limit=limit)
    except DatabaseUnavailableError as error:
        raise _history_error(error) from error

    items = [
        ScanHistoryItem(
            id=record.id,
            url=record.url,
            prediction=record.prediction,
            probability=record.probability,
            risk_score=record.risk_score,
            risk_level=record.risk_level,
            model_name=record.model_name,
            model_version=record.model_version,
            created_at=record.created_at,
        )
        for record in records
    ]
    return ScanHistoryList(scans=items, count=len(items))


@router.get("/history/{scan_id}", response_model=ScanHistoryDetail)
def history_detail(scan_id: int) -> ScanHistoryDetail:
    try:
        record = scan_history.get_scan(scan_id)
    except DatabaseUnavailableError as error:
        raise _history_error(error) from error
    if record is None:
        raise HTTPException(status_code=404, detail="Scan record not found")
    return ScanHistoryDetail(
        id=record.id,
        url=record.url,
        prediction=record.prediction,
        probability=record.probability,
        risk_score=record.risk_score,
        risk_level=record.risk_level,
        model_name=record.model_name,
        model_version=record.model_version,
        created_at=record.created_at,
        features=record.features,
        explanation=record.explanation,
    )


@router.delete("/history/{scan_id}", status_code=204)
def history_delete(scan_id: int) -> Response:
    try:
        deleted = scan_history.delete_scan(scan_id)
    except DatabaseUnavailableError as error:
        raise _history_error(error) from error
    if not deleted:
        raise HTTPException(status_code=404, detail="Scan record not found")
    return Response(status_code=204)


# ─── Email scan endpoint ─────────────────────────────────────────────────────

@router.post("/email/scan", response_model=EmailScanResponse)
def email_scan(request: EmailScanRequest) -> EmailScanResponse:
    """Scan an email using the hybrid risk engine.

    Combines:
    - Email phishing classifier (validated)
    - URL analysis via RandomForest v2c (validated)
    - AI-generation classifier (EXPERIMENTAL)
    - Watermark detection (EXPERIMENTAL)

    AI-generated text is NOT treated as phishing.
    Watermark presence indicates provenance, not phishing.
    """
    from app.services.email_analyzer import EmailAnalyzer

    # Validate inputs
    body = (request.body or "").strip()
    subject = (request.subject or "").strip()
    sender = (request.sender or "").strip()
    urls = request.urls or []

    if not body and not subject:
        raise HTTPException(
            status_code=422,
            detail="At least one of 'body' or 'subject' must be provided.",
        )

    # Run email classifiers
    analyzer = EmailAnalyzer.get()
    phishing_result = analyzer.predict_phishing(body)
    ai_result = analyzer.predict_ai(body)

    # Run URL scanner on each URL
    url_results = []
    predictor = Predictor.get()
    for url in urls:
        try:
            url_result = predictor.predict(url)
            url_results.append(url_result)
        except (InvalidURLError, ModelNotLoadedError):
            url_results.append({
                "url": url,
                "prediction": "ERROR",
                "probability": 0.0,
                "risk_score": 0,
                "risk_level": "LOW",
                "explanation": [],
            })

    # Watermark detection (experimental, may be unavailable)
    watermark_result_data = None
    try:
        from watermark.detector.detector import WatermarkDetector as WD
        wm_detector = WD(secret_key="research-only-key", gamma=0.5)
        combined_text = f"{subject}\n{body}" if subject else body
        wm_detection = wm_detector.detect(body) if body else wm_detector.detect(combined_text)
        if not wm_detection.detected and subject and body:
            comb_detection = wm_detector.detect(combined_text)
            if comb_detection.detected:
                wm_detection = comb_detection
        watermark_result_data = {
            "detected": wm_detection.detected,
            "confidence": wm_detection.confidence,
            "algorithm": wm_detection.algorithm,
            "provenance": wm_detection.provenance,
            "status": "ok",
        }
    except Exception:
        watermark_result_data = {
            "detected": False,
            "confidence": 0.0,
            "algorithm": None,
            "provenance": None,
            "status": "unavailable",
        }

    # Run hybrid engine
    engine = HybridEngine()
    result = engine.evaluate(
        phishing_result=phishing_result,
        ai_result=ai_result,
        watermark_result=watermark_result_data,
        url_results=url_results,
    )

    # Build response
    evidence = result["evidence_breakdown"]
    url_scan_results = [
        URLScanResult(
            url=r.get("url", ""),
            prediction=r.get("prediction", "UNKNOWN"),
            probability=r.get("probability", 0.0),
            risk_score=r.get("risk_score", 0),
            risk_level=r.get("risk_level", "LOW"),
            explanation=r.get("explanation", []),
        )
        for r in url_results
    ]

    watermark_out = WatermarkResult(
        detected=result.get("watermark_detected", False),
        confidence=result.get("watermark_confidence", 0.0),
        algorithm=watermark_result_data.get("algorithm") if watermark_result_data else None,
        provenance=watermark_result_data.get("provenance") if watermark_result_data else None,
    )

    return EmailScanResponse(
        email_prediction=result["email_prediction"],
        phishing_probability=result["phishing_probability"],
        ai_probability=result["ai_probability"],
        watermark_detected=watermark_out.detected,
        watermark_confidence=watermark_out.confidence,
        url_results=url_scan_results,
        risk_score=result["risk_score"],
        risk_level=result["risk_level"],
        explanation=[
            {
                "feature": e["feature"],
                "value": e["value"],
                "impact": e["impact"],
                "direction": e["direction"],
            }
            for e in result["explanation"]
        ],
        evidence_breakdown=EvidenceBreakdown(
            phishing_evidence=[
                EvidenceItem(**e) for e in evidence.get("phishing_evidence", [])
            ],
            url_evidence=[
                EvidenceItem(**e) for e in evidence.get("url_evidence", [])
            ],
            ai_generation_evidence=[
                EvidenceItem(**e) for e in evidence.get("ai_generation_evidence", [])
            ],
            watermark_evidence=[
                EvidenceItem(**e) for e in evidence.get("watermark_evidence", [])
            ],
        ),
        statuses=result.get("statuses", {}),
    )


# ─── Watermark scan endpoint ──────────────────────────────────────────────────

@router.post("/watermark/scan", response_model=WatermarkScanResponse)
def watermark_scan(request: WatermarkScanRequest) -> WatermarkScanResponse:
    """Scan text for statistical watermark signals (Kirchenbauer et al. ICML 2023)
    and zero-width character (ZWC) provenance signatures.

    Returns Z-score, p-value, green/red token breakdown, and provenance detection.
    """
    from watermark.detector.detector import WatermarkDetector, _TOKEN_RE, _vocab_partition

    text = (request.text or "").strip()
    if not text:
        raise HTTPException(
            status_code=422,
            detail="Text payload cannot be empty.",
        )

    detector = WatermarkDetector(
        secret_key=request.secret_key,
        gamma=request.gamma,
    )
    detection = detector.detect(text)

    # Detailed per-token partition breakdown
    tokens = _TOKEN_RE.findall(text)
    unique_tokens = sorted(set(t.lower() for t in tokens))
    token_breakdown: list[TokenBreakdown] = []

    for pos in range(len(tokens)):
        start = max(0, pos - 1)
        context = " ".join(t.lower() for t in tokens[start:pos])
        green, _ = _vocab_partition(request.secret_key, context, unique_tokens, request.gamma)
        is_green = tokens[pos].lower() in green
        token_breakdown.append(TokenBreakdown(
            token=tokens[pos],
            is_green=is_green,
            context=context,
        ))

    # Check zero-width character hash signature
    zwc_count = text.count("\u200b")
    has_hash_signature = zwc_count >= 3

    # If hash signature detected, mark algorithm as dual-layer or hash_sig
    detected = detection.detected or has_hash_signature
    confidence = max(detection.confidence, 0.99 if has_hash_signature else 0.0)
    algorithm = (
        "dual-layer" if (detection.detected and has_hash_signature)
        else ("kgw" if detection.detected else ("hash_sig" if has_hash_signature else None))
    )

    return WatermarkScanResponse(
        detected=detected,
        confidence=confidence,
        algorithm=algorithm,
        z_score=detection.z_score,
        p_value=detection.p_value,
        green_count=detection.green_count,
        total_tokens=detection.total_tokens,
        green_ratio=detection.green_ratio,
        confidence_level=detection.confidence_level if not has_hash_signature else ("99.9%" if detection.detected else "99%"),
        gamma=request.gamma,
        notes=detection.notes,
        tokens=token_breakdown,
        has_hash_signature=has_hash_signature,
        zwc_count=zwc_count,
    )

