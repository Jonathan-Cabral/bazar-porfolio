FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# 1 worker + threads: ideal para a demo com SQLite (evita lock entre processos).
# Com Postgres, pode aumentar --workers à vontade.
CMD exec gunicorn --bind :$PORT --workers 1 --threads 8 --timeout 60 app:app
