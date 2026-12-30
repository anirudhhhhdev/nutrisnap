# Production image for the nutrisnap API (used by Render; also runs anywhere Docker does).
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
# CLIP ONNX weights are fetched at build time, not committed: the fp32 text tower, and the fp32 vision
# tower quantised here to int8 (per-channel) and then deleted (~345 MB kept).
# The build fails if the model can't be loaded, so a broken version never replaces a working one.
# The fp32 text tower only runs here, to pre-build the cached label embeddings; it is not loaded per request.
RUN python -m scripts.download_models \
 && python -c "from app import recognize as r; r.load_model(); s = r.model_state(); assert s['loaded'], s['error']"

RUN useradd --create-home --uid 10001 app && chown -R app /app
USER app

ENV ENV=production \
    TRUST_PROXY=true
EXPOSE 8000
# Render sets $PORT. uvicorn's own proxy-header handling is off (--no-proxy-headers): with
# --forwarded-allow-ips='*' it trusted the client-controlled leftmost X-Forwarded-For entry, which let
# anyone reset the login rate limit. app/ratelimit.client_ip reads only the entries Render/Vercel add.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-proxy-headers"]
