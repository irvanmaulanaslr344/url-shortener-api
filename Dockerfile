# Menggunakan image resmi Python 3.14 versi ramping
FROM python:3.14-slim

# Menyalin binary uv terbaru langsung dari image resmi Astral
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Mengatur folder kerja dan menonaktifkan file bytecode Python
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Memasang dependency terlebih dahulu agar memanfaatkan layer cache Docker
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
# Menyalin seluruh kode aplikasi dan konfigurasi migrasi Alembic
COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app

# Membuka port aplikasi FastAPI
EXPOSE 8000

# Menjalankan migrasi database lalu menyalakan server Uvicorn
CMD ["sh", "-c", "uv run --no-sync alembic upgrade head && uv run --no-sync uvicorn app.main:app --host 0.0.0.0 --port 8000"]
