# PhishMark-ML Deployment Guide

**Watermarking and Machine Learning Framework for High-Accuracy Detection of AI-Generated Phishing Emails**

This repository is packaged as a unified single-origin application (~150 MB runtime, excluding raw training datasets): FastAPI serves both the REST API (`/api/*`) and the static web UI (`/`, `/scanner.html`, `/dashboard.html`, `/model-performance.html`, etc.).

---

## 1. Local Production Run (Single Port)

Run from the `backend` folder so FastAPI serves both the UI and ML API on `http://127.0.0.1:8000`:

```powershell
cd backend
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Then open:
- **Web App**: `http://127.0.0.1:8000/`
- **Hybrid Email & Watermark Scanner**: `http://127.0.0.1:8000/scanner.html`
- **API Health**: `http://127.0.0.1:8000/api/health`
- **Swagger Docs**: `http://127.0.0.1:8000/docs`

---

## 2. Docker Deployment (Any Cloud / VPS)

```bash
docker build -t phishmark-ml .
docker run -d -p 8000:8000 -e PORT=8000 --name phishmark-ml phishmark-ml
```

- Health check endpoint: `GET /api/health`
- Optional environment variables:
  - `PORT` (default `8000`)
  - `PHISHMARK_DB_PATH` (SQLite path, e.g. `/tmp/phishmark.db` or a mounted volume path `/data/phishmark.db`)
  - `ALLOWED_ORIGINS` (comma-separated CORS origins if hosting frontend separately)

---

## 3. Deploy to Render (`render.yaml` included)

1. Push this repository to GitHub (note: `backend/ml/models/model_v2c.joblib` is ~156 MB, so enable **Git LFS** for `*.joblib` before pushing to GitHub, or deploy from a container registry).
2. In Render Dashboard, choose **New + -> Blueprint** and select this repository.
3. Render automatically reads `render.yaml` and builds the `Dockerfile` web service.

---

## 4. Deploy to Railway (`railway.toml` included)

1. Connect your repository in Railway (or run `railway up` with the Railway CLI).
2. Railway automatically detects `railway.toml` and builds using `Dockerfile` with health checks on `/api/health`.

---

## 5. Deploy to Google Cloud Run

```bash
gcloud run deploy phishmark-ml \
  --source . \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --memory 2Gi \
  --port 8000
```

> **Note:** Allocate at least **2 GiB RAM** on your cloud container because loading `model_v2c.joblib` (Random Forest) + SHAP + TF-IDF email classifiers requires ~420 MB steady-state RSS plus startup overhead.
