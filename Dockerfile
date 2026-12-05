FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
ENV DUCKDB_PATH=/app/data/rosetta.duckdb
ENV PYTHONPATH=/app

RUN mkdir -p /app/data

EXPOSE 8501
CMD ["streamlit", "run", "dashboard/app.py", "--server.address", "0.0.0.0", "--server.port", "8501"]
