FROM python:3.13-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
RUN useradd -m app && chown -R app /app
USER app
# Render sets PORT. SERVICE picks which app this image runs (one image, several services).
ENV SERVICE=api
CMD ["sh", "-c", "case $SERVICE in \
  vendor) exec uvicorn week01_vendor_followup.app:app --host 0.0.0.0 --port ${PORT:-8000};; \
  mock) exec uvicorn mock_api.app:app --host 0.0.0.0 --port ${PORT:-8000};; \
  mcp) exec python -m week06_board_agent.finance_mcp_server --http;; \
  *) exec uvicorn service:app --host 0.0.0.0 --port ${PORT:-8000};; esac"]
