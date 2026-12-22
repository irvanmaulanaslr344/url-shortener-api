import logging

import redis
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import pengaturan
from app.core.database import waktu_utc_sekarang
from app.core.redis import ambil_klien_redis
from app.repositories import url_repository

# Logger untuk mencatat gangguan Redis tanpa menghentikan proses redirect
pencatat = logging.getLogger(__name__)


# Membaca alamat tujuan langsung dari cache Redis berdasarkan kode pendek
def _ambil_dari_cache(kode_pendek: str) -> str | None:
    try:
        klien = ambil_klien_redis()
        return klien.get(f"url:{kode_pendek}")
    except redis.RedisError as kesalahan:
        pencatat.warning("Redis tidak dapat diakses saat membaca cache: %s", kesalahan)
        return None


# Menyimpan alamat tujuan ke cache Redis dengan TTL yang tidak melewati masa kedaluwarsa URL
def _simpan_ke_cache(kode_pendek: str, url_tujuan: str, ttl_detik: int) -> None:
    if ttl_detik < 1:
        return
    try:
        klien = ambil_klien_redis()
        klien.setex(f"url:{kode_pendek}", ttl_detik, url_tujuan)
    except redis.RedisError as kesalahan:
        pencatat.warning("Redis tidak dapat diakses saat menyimpan cache: %s", kesalahan)


# Mencari URL tujuan lewat Redis terlebih dahulu lalu fallback ke MySQL jika belum ada di cache
def ambil_tujuan_redirect(sesi: Session, kode_pendek: str) -> str:
    # Langkah 1: cek cache Redis untuk redirect cepat (cache hit)
    url_dari_cache = _ambil_dari_cache(kode_pendek)
    if url_dari_cache is not None:
        return url_dari_cache

    # Langkah 2: ambil data dari MySQL jika tidak ada di Redis (cache miss)
    data_url = url_repository.ambil_url_dari_kode(sesi, kode_pendek)
    if data_url is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tautan pendek tidak ditemukan. Periksa kembali alamat yang Anda buka.",
        )

    # Langkah 3: tolak tautan yang sudah dinonaktifkan oleh pemiliknya
    if not data_url.is_active:
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="Tautan pendek ini sudah dinonaktifkan dan tidak dapat diakses lagi.",
        )

    # Langkah 4: periksa masa berlaku tautan dan hitung TTL cache Redis yang aman
    waktu_sekarang = waktu_utc_sekarang()
    ttl_cache = pengaturan.REDIS_CACHE_TTL_DETIK

    if data_url.expires_at is not None:
        if data_url.expires_at <= waktu_sekarang:
            raise HTTPException(
                status_code=status.HTTP_410_GONE,
                detail="Masa berlaku tautan pendek ini sudah habis (kedaluwarsa).",
            )
        sisa_detik = int((data_url.expires_at - waktu_sekarang).total_seconds())
        ttl_cache = min(pengaturan.REDIS_CACHE_TTL_DETIK, sisa_detik)

    # Langkah 5: simpan hasil pencarian ke Redis untuk mempercepat kunjungan berikutnya
    _simpan_ke_cache(kode_pendek, data_url.long_url, ttl_cache)
    return data_url.long_url