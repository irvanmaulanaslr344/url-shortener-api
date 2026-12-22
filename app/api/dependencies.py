import logging
from typing import Annotated

import redis
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import pengaturan
from app.core.database import ambil_sesi_db
from app.core.redis import ambil_klien_redis
from app.core.security import baca_access_token
from app.models.user import User
from app.repositories import user_repository

# Logger untuk mencatat gangguan Redis saat pengecekan rate limit
pencatat = logging.getLogger(__name__)

# Mengambil Bearer token dari header Authorization tanpa pesan error bawaan berbahasa Inggris
skema_bearer = HTTPBearer(auto_error=False)

# Alias tipe agar kode endpoint lebih ringkas dan rapi
SesiDb = Annotated[Session, Depends(ambil_sesi_db)]
KredensialBearer = Annotated[HTTPAuthorizationCredentials | None, Depends(skema_bearer)]


# Mengambil alamat IP pengunjung dari header proxy atau koneksi langsung
def ambil_ip_klien(request: Request) -> str:
    header_terusan = request.headers.get("x-forwarded-for")
    if header_terusan:
        return header_terusan.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "tidak-diketahui"


# Memeriksa JWT dari header dan mengembalikan data pengguna yang sedang login
def ambil_pengguna_aktif(
    sesi: SesiDb,
    kredensial: KredensialBearer,
) -> User:
    if kredensial is None or not kredensial.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Anda harus masuk (login) terlebih dahulu untuk mengakses layanan ini.",
        )

    id_pengguna, pesan_error = baca_access_token(kredensial.credentials)
    if pesan_error is not None or id_pengguna is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=pesan_error or "Token akses tidak valid.",
        )

    pengguna = user_repository.ambil_pengguna_dari_id(sesi, id_pengguna)
    if pengguna is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Akun Anda tidak ditemukan. Silakan masuk kembali.",
        )

    return pengguna


# Membatasi pembuatan tautan pendek maksimal 10 kali per menit untuk setiap alamat IP
def cek_batas_buat_url(request: Request) -> None:
    ip_klien = ambil_ip_klien(request)
    kunci_batas = f"rate_limit:create_url:{ip_klien}"

    try:
        klien = ambil_klien_redis()
        jumlah_permintaan = klien.incr(kunci_batas)

        # Mengatur masa berlaku penghitung selama 1 menit saat permintaan pertama masuk
        if jumlah_permintaan == 1 or klien.ttl(kunci_batas) == -1:
            klien.expire(kunci_batas, pengaturan.RATE_LIMIT_JENDELA_DETIK)

        if jumlah_permintaan > pengaturan.RATE_LIMIT_MAKS_REQUEST:
            sisa_tunggu = max(int(klien.ttl(kunci_batas)), 1)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    f"Anda terlalu sering membuat tautan pendek. "
                    f"Batas maksimal {pengaturan.RATE_LIMIT_MAKS_REQUEST} kali per menit, "
                    f"silakan coba lagi dalam {sisa_tunggu} detik."
                ),
            )
    except redis.RedisError as kesalahan:
        # Tetap izinkan permintaan jika Redis mati agar layanan tidak terhenti
        pencatat.warning("Redis tidak dapat diakses untuk rate limit: %s", kesalahan)


# Alias tipe untuk endpoint yang wajib login
PenggunaAktif = Annotated[User, Depends(ambil_pengguna_aktif)]