# API image: FastAPI + the RAG graph. The corpus lives in Postgres (docker-compose.yml), not in the image.
FROM python:3.13-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
COPY sql sql
USER nobody
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=4)"
# client IPs (sign-in limits) come from the web app proxy's X-Client-IP, checked with PROXY_SECRET (app/api/gate.py);
# X-Forwarded-For is written by the caller, so it is never trusted
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers"]
