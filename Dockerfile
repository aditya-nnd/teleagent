FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py solver.py protocol.py cloud_db.py cloud_health.py .
CMD ["python", "-u", "main.py", "listen"]
