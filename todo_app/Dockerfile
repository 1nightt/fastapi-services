FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir -p /app/data && chown 10001:10001 /app/data
COPY main.py .
ENV DATA_DIR=/app/data PYTHONDONTWRITEBYTECODE=1
VOLUME ["/app/data"]
USER 10001:10001
EXPOSE 80
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "80"]
