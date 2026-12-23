# PhishMark-ML

**Watermarking and Machine Learning Framework for High-Accuracy Detection of AI-Generated Phishing Emails**

PhishMark-ML is a multi-modal cybersecurity framework combining lexical URL classification, email phishing NLP stylometry, statistical token watermarking (Kirchenbauer et al., ICML 2023 + zero-width `U+200B` provenance hashes), and TreeSHAP explainability under a strict safety invariant.

---

## Key Capabilities

- **Hybrid Email Analysis (`POST /api/email/scan`)**: Synthesizes email NLP phishing probability, embedded URL risk scores, AI generation signals, and statistical watermark detection into a unified risk verdict (`LOW` / `MEDIUM` / `HIGH` / `CRITICAL`).
- **Statistical Watermark Detector (`POST /api/watermark/scan`)**: Performs one-sample $Z$-test hypothesis testing on green-token partitions (`HMAC-SHA256`) and verifies dual-layer zero-width (`U+200B`) provenance tags.
- **Zero-Day URL Scanner (`POST /api/scan`)**: Extracts 32 deterministic lexical/structural features (without ever fetching or executing untrusted URLs) and scores them using a Random Forest classifier (`model_v2c.joblib`, 98.3% test accuracy, 99.7% ROC-AUC) with local TreeSHAP feature attributions.
- **Mathematical Safety Invariant**: AI generation and watermark detection signals indicate synthesis provenance only and never elevate a benign email to `PHISH`.
- **Unified Web Console**: Interactive multi-page UI (`/`, `/scanner.html`, `/dashboard.html`, `/model-performance.html`, `/report-showcase.html`, `/history.html`, `/analytics.html`).

---

## Project Structure

```text
├── index.html                  # Landing page
├── scanner.html                # Hybrid Email Analysis, URL Scanner & Watermark Detection
├── result.html                 # Multi-modal scan forensics & SHAP breakdown
├── dashboard.html              # Live security metrics & recent scans
├── model-performance.html      # Testing strategies & benchmark evaluation
├── report-showcase.html        # Architecture diagrams & research overview
├── css/ & js/                  # Styling & dynamic same-origin API config
├── assets/images/              # 300-DPI architecture & benchmark figures
├── backend/
│   ├── app/                    # FastAPI server, SQLite scan history, hybrid engine
│   ├── ml/                     # Lexical feature extractor & trained joblib models
│   ├── watermark/              # KGW watermark detector & dual-layer embedder
│   └── requirements.txt
├── Dockerfile                  # Production container (single-origin FastAPI + UI)
├── render.yaml                 # Render Blueprint configuration
├── railway.toml                # Railway deployment configuration
└── DEPLOYMENT.md               # Local, Docker & Cloud deployment guide
```

---

## Quick Start (Unified Local Production Server)

> **Note:** Trained ML model weights (`*.joblib`, including the 156 MB Random Forest model) are tracked with **Git LFS**. Make sure Git LFS is installed (`git lfs pull`) before running.

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Open **`http://127.0.0.1:8000/`** for the web interface, or **`http://127.0.0.1:8000/docs`** for the Swagger API documentation.

---

## Docker & Cloud Deployment

```bash
docker build -t phishmark-ml .
docker run -d -p 8000:8000 -e PORT=8000 --name phishmark-ml phishmark-ml
```

See [`DEPLOYMENT.md`](./DEPLOYMENT.md) for **Render**, **Railway**, and **Google Cloud Run** deployment instructions.
