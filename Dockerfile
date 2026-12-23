FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

WORKDIR /app

# libgomp1 provides OpenMP required by scikit-learn / xgboost / shap wheels
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /app/backend/requirements.txt

# Copy unified frontend static assets + report download
COPY *.html /app/
COPY css /app/css
COPY js /app/js
COPY assets /app/assets
COPY PhishMark-ML_Minor_Project_Report.docx /app/

# Copy FastAPI backend, watermark engine, feature extractors, and runtime ML models
COPY backend /app/backend
RUN mkdir -p /app/backend/data

WORKDIR /app/backend

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=15s --start-period=30s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", 8000)}/api/health', timeout=12)" || exit 1

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
