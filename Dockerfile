# Použití stabilního a lehkého Python obrazu
FROM python:3.12-slim

# Nastavení pracovního adresáře a proměnných prostředí
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

# Instalace systémových závislostí pro kompilaci v případě potřeby
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Instalace Python závislostí
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Kopírování zdrojových kódů a migrací
COPY alembic.ini .
COPY alembic/ ./alembic/
COPY src/ ./src/

# Vystavení portu
EXPOSE 8000

# Spuštění migrací a následný start FastAPI serveru
CMD ["sh", "-c", "alembic upgrade head && uvicorn src.main:app --host 0.0.0.0 --port 8000"]
