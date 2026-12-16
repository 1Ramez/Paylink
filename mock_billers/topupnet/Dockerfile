FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    BILLER_CODE=TOPUPNET \
    PORT=8103 \
    SETTLEMENTS_DIR=/data/settlements

WORKDIR /app

COPY mock_billers/server.py ./server.py

EXPOSE 8103
CMD ["python", "server.py"]
