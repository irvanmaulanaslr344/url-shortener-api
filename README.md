# Menulis README.md lengkap dan siap di-push ke GitHub
@'
# URL Shortener & Analytics API

RESTful API pemendek URL (Modular Monolith) yang dibangun dengan **Python 3.14**, **FastAPI**, **SQLAlchemy 2.0**, **MySQL**, dan **Redis**. Dilengkapi autentikasi JWT dengan rotasi refresh token, caching redirect, rate limiting, serta analitik klik secara asinkron.

## Fitur Utama

- **Autentikasi & Keamanan:** Register, login, refresh token rotation (di-hash SHA-256), logout, dan hashing password dengan Argon2.
- **Manajemen URL:** Pembuatan short code otomatis (Base62, 6 karakter), dukungan custom alias, pagination & sorting, update `long_url`, soft delete, serta masa kedaluwarsa (`expires_at`).
- **Redirect Cepat:** Redirect `HTTP 302` dengan cache Redis (`Cache-Control: no-store`) dan fallback otomatis ke MySQL jika Redis sedang tidak tersedia.
- **Rate Limiting:** Pembatasan pembuatan URL (`10 request/IP/menit`) berbasis Redis dengan mode *fail-open*.
- **Analitik Klik Asinkron:** Pencatatan klik melalui `BackgroundTasks` dengan retry hingga 3 kali tanpa mengganggu kecepatan redirect.
- **Siap Kontainerisasi:** Dilengkapi `Dockerfile` dan `docker-compose.yml` untuk menjalankan API, MySQL 8.4, dan Redis 7 secara terisolasi.

## Tech Stack

- **Bahasa & Package Manager:** Python 3.14, `uv`
- **Framework:** FastAPI, Uvicorn, Pydantic v2, Pydantic Settings
- **Database & ORM:** MySQL 8.x, SQLAlchemy 2.0, Alembic
- **Cache & Rate Limit:** Redis 7 (`redis-py`)
- **Keamanan:** PyJWT, `pwdlib[argon2]`
- **Testing:** `pytest`, `httpx`, `testcontainers`
- **Container:** Docker & Docker Compose

## Struktur Project

```text
url-shortener/
├── alembic/                 # Migrasi database Alembic
├── app/
│   ├── api/
│   │   ├── dependencies.py  # Dependency sesi DB, IP, JWT, rate limit
│   │   └── v1/              # Route auth, urls, analytics, redirect
│   ├── core/                # Config, database, redis, security
│   ├── models/              # Model SQLAlchemy (users, refresh_tokens, urls, clicks)
│   ├── repositories/        # Query database murni
│   ├── schemas/             # Skema request & response Pydantic v2
│   ├── services/            # Logika bisnis, caching, fallback, retry analitik
│   ├── utils/               # Generator Base62 & validator
│   └── main.py              # Entry point & centralized error handler
├── tests/
│   ├── conftest.py
│   ├── unit/
│   ├── functional/
│   └── integration/
├── .env.example
├── alembic.ini
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── pytest.ini
└── uv.lock
```

## Konfigurasi Environment

Salin `.env.example` menjadi `.env`, lalu sesuaikan nilainya:

```powershell
Copy-Item .env.example .env
```

Variabel yang digunakan:
- `NAMA_APLIKASI`
- `BASE_URL`
- `DATABASE_URL`
- `REDIS_URL`
- `REDIS_CACHE_TTL_DETIK`
- `JWT_SECRET_KEY`
- `JWT_ALGORITHM`
- `ACCESS_TOKEN_EXPIRE_MENIT`
- `REFRESH_TOKEN_EXPIRE_HARI`
- `RATE_LIMIT_MAKS_REQUEST`
- `RATE_LIMIT_JENDELA_DETIK`

## Cara Menjalankan

### 1. Menggunakan Docker Compose (Direkomendasikan)

MySQL dan Redis berjalan di jaringan internal Docker sehingga tidak bentrok dengan layanan lokal (seperti XAMPP).

```powershell
# Build dan jalankan seluruh layanan di background
docker compose up --build -d

# Cek status container
docker compose ps

# Pantau log API
docker compose logs -f api
```

Akses setelah berjalan:
- **Health Check:** `http://localhost:8000/health`
- **Swagger UI:** `http://localhost:8000/docs`

Untuk menghentikan seluruh container:

```powershell
docker compose down
```

### 2. Pengembangan Lokal (Tanpa Docker)

Pastikan Python 3.14, `uv`, MySQL (misal XAMPP), dan Redis sudah aktif di komputer kamu.

```powershell
# Pasang dependency
uv sync

# Jalankan migrasi database
uv run alembic upgrade head

# Jalankan server development
uv run uvicorn app.main:app --reload
```

## Daftar Endpoint API

| Method | Endpoint | Akses | Keterangan |
|---|---|---|---|
| `GET` | `/health` | Publik | Cek status server & koneksi Redis |
| `POST` | `/api/v1/auth/register` | Publik | Daftar akun baru (`201`, duplikat `409`) |
| `POST` | `/api/v1/auth/login` | Publik | Login & terima access/refresh token (`200`, gagal `401`) |
| `POST` | `/api/v1/auth/refresh` | Refresh Token | Rotasi refresh token (`200`, tidak valid `401`) |
| `POST` | `/api/v1/auth/logout` | JWT | Cabut refresh token aktif (`200`) |
| `GET` | `/api/v1/auth/me` | JWT | Ambil profil pengguna aktif (`200`) |
| `POST` | `/api/v1/urls` | JWT | Buat short URL, limit 10 req/IP/menit (`201`, duplikat `409`, limit `429`) |
| `GET` | `/api/v1/urls` | JWT | Daftar URL milik sendiri dengan pagination & sorting (`200`) |
| `PATCH` | `/api/v1/urls/{short_code}` | JWT | Ubah `long_url` & hapus cache Redis (`200`, bukan pemilik `403`, hilang `404`) |
| `DELETE` | `/api/v1/urls/{short_code}` | JWT | Soft delete URL & hapus cache Redis (`204`) |
| `GET` | `/api/v1/urls/{short_code}/stats` | JWT | Total klik, klik harian, & rincian perangkat (`200`, bukan pemilik `403`) |
| `GET` | `/{short_code}` | Publik | Redirect `HTTP 302` (`404` jika tidak ada, `410` jika expired/nonaktif) |

## Pengujian

```powershell
# Jalankan seluruh test
uv run pytest -v

# Jalankan hanya unit & functional test
uv run pytest tests/unit tests/functional -v

# Jalankan integration test (membutuhkan Docker)
uv run pytest tests/integration -v
```
'@ | Set-Content -Path "README.md" -Encoding UTF8
