FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY soa ./soa
EXPOSE 8000 8001 8002
CMD ["sh", "-c", "uvicorn soa.${APP:-bus}:app --host 0.0.0.0 --port ${PORT:-8000}"]
