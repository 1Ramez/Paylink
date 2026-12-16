# One image for the three mock billers; the service picks the app with BILLER_APP:
# mock_billers.electroco:app, mock_billers.aquaco:app or mock_billers.topupnet:app.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    BILLER_APP=mock_billers.electroco:app

WORKDIR /app
RUN pip install --no-cache-dir "fastapi>=0.115,<1.0" "uvicorn[standard]>=0.30,<1.0" \
    "httpx>=0.27,<1.0"
COPY mock_billers ./mock_billers

EXPOSE 9000
HEALTHCHECK --interval=10s --timeout=3s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:9000/health')"
CMD ["sh", "-c", "exec uvicorn ${BILLER_APP} --host 0.0.0.0 --port 9000"]
