from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.v1.analytics import router as router_analytics
from app.api.v1.auth import router as router_auth
from app.api.v1.redirect import router as router_redirect
from app.api.v1.urls import router as router_urls
from app.core.config import pengaturan
from app.core.redis import cek_koneksi_redis

# Peta arti kode status HTTP ke bahasa Indonesia yang mudah dipahami orang awam
ARTI_STATUS_HTTP: dict[int, str] = {
    400: "Permintaan Tidak Valid",
    401: "Belum Masuk atau Sesi Habis",
    403: "Akses Ditolak",
    404: "Data Tidak Ditemukan",
    409: "Data Sudah Terdaftar",
    410: "Tautan Sudah Kedaluwarsa atau Dinonaktifkan",
    422: "Format Data Tidak Sesuai",
    429: "Terlalu Banyak Permintaan",
    500: "Terjadi Gangguan pada Server",
    503: "Layanan Sedang Tidak Tersedia",
}

# Membuat objek utama aplikasi FastAPI dengan dokumentasi OpenAPI
app = FastAPI(
    title=pengaturan.NAMA_APLIKASI,
    version="1.0.0",
)


# Menangani seluruh error HTTP agar selalu menampilkan kode status dan pesan ramah awam
@app.exception_handler(HTTPException)
async def tangani_error_http(
    request: Request, kesalahan: HTTPException
) -> JSONResponse:
    label_status = ARTI_STATUS_HTTP.get(
        kesalahan.status_code, "Terjadi Kesalahan Permintaan"
    )
    return JSONResponse(
        status_code=kesalahan.status_code,
        content={
            "kode_status": kesalahan.status_code,
            "status": label_status,
            "pesan": kesalahan.detail,
        },
    )


# Menangani error validasi input (422) agar kolom yang salah mudah dibaca pengguna
@app.exception_handler(RequestValidationError)
async def tangani_validasi_gagal(
    request: Request, kesalahan: RequestValidationError
) -> JSONResponse:
    daftar_kesalahan = []
    for item in kesalahan.errors():
        nama_kolom = ".".join(str(bagian) for bagian in item["loc"] if bagian != "body")
        pesan_bersih = item["msg"].replace("Value error, ", "")
        daftar_kesalahan.append({"kolom": nama_kolom, "pesan": pesan_bersih})

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={
            "kode_status": status.HTTP_422_UNPROCESSABLE_CONTENT,
            "status": ARTI_STATUS_HTTP[422],
            "pesan": "Beberapa data yang Anda kirim belum sesuai format. Silakan periksa kembali.",
            "detail_kesalahan": daftar_kesalahan,
        },
    )


# Endpoint cek kesehatan server beserta status koneksi Redis
@app.get("/health", tags=["Sistem"])
def cek_kesehatan_server() -> dict[str, str]:
    status_redis = "aktif" if cek_koneksi_redis() else "tidak aktif (fallback ke MySQL)"
    return {
        "status": "Server aktif dan siap digunakan",
        "redis": status_redis,
    }


# Mendaftarkan seluruh rute API versi 1
app.include_router(router_auth, prefix="/api/v1")
app.include_router(router_urls, prefix="/api/v1")
app.include_router(router_analytics, prefix="/api/v1")

# Mendaftarkan rute redirect paling akhir agar tidak menimpa rute sistem lainnya
app.include_router(router_redirect)