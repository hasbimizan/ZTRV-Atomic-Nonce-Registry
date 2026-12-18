FROM python:3.14.10-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/mcp
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils && rm -rf /var/lib/apt/lists/*
COPY shared/requirements.lock ./requirements.lock
RUN pip install --no-cache-dir --require-hashes -r requirements.lock
COPY mcp/ ./mcp/
COPY callback/ ./callback/
RUN mkdir /data /proofs && chmod 777 /data /proofs
USER 65534:65534
CMD ["python", "mcp/server.py"]
