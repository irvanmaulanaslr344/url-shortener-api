import math

import redis
from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import pengaturan
from app.core.redis import ambil_klien_redis
from app.models.url import Url
from app.models.user import User
from app.repositories import url_repository
from app.schemas.url import (
    ItemDaftarUrl,
    PermintaanBuatUrl,
    PermintaanUbahUrl,
    ResponsDaftarUrl,
    ResponsUrl,
)
from app.utils.base62 import buat_kode_base62
from app.utils.validators import KATA_TERLARANG

# Batas percobaan pembuatan ulang kode Base62 jika terjadi tabrakan kode (collision)
MAKS_PERCOBAAN_KODE = 10


# Membentuk alamat lengkap tautan pendek berdasarkan BASE_URL di file .env
def _bentuk_url_pendek(kode_pendek: str) -> str:
    alamat_dasar = pengaturan.BASE_URL.rstrip("/")
    return f"{alamat_dasar}/{kode_pendek}"


# Menghapus cache tautan dari Redis agar perubahan segera berlaku tanpa crash jika Redis mati
def _hapus_cache_url(kode_pendek: str) -> None:
    try:
        klien = ambil_klien_redis()
        klien.delete(f"url:{kode_pendek}")
    except redis.RedisError:
        pass


# Mengubah objek model Url menjadi format respons standar 
def _konversi_respons_url(data_url: Url) -> ResponsUrl:
    return ResponsUrl(
        short_code=data_url.short_code,
        short_url=_bentuk_url_pendek(data_url.short_code),
        long_url=data_url.long_url,
        is_active=data_url.is_active,
        expires_at=data_url.expires_at,
    )


# Memastikan tautan ada dan benar-benar dimiliki oleh pengguna yang sedang login
def _ambil_url_milik_pengguna(
    sesi: Session, kode_pendek: str, id_pengguna: int
) -> Url:
    data_url = url_repository.ambil_url_dari_kode(sesi, kode_pendek)
    if data_url is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tautan pendek tidak ditemukan.",
        )

    if data_url.user_id != id_pengguna:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Anda tidak memiliki izin untuk mengakses atau mengubah tautan milik pengguna lain.",
        )

    return data_url


# Membuat tautan pendek baru menggunakan alias kustom atau kode Base62 otomatis
def buat_url_pendek(
    sesi: Session, pengguna_aktif: User, data: PermintaanBuatUrl
) -> ResponsUrl:
    # Jalur pertama: pengguna menentukan alias kustom sendiri
    if data.custom_alias is not None:
        sudah_ada = url_repository.ambil_url_dari_kode(sesi, data.custom_alias)
        if sudah_ada is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Alias kustom ini sudah dipakai. Silakan gunakan nama alias lain.",
            )

        url_baru = Url(
            user_id=pengguna_aktif.id,
            short_code=data.custom_alias,
            long_url=data.long_url,
            custom_alias=True,
            expires_at=data.expires_at,
            is_active=True,
        )
        try:
            url_repository.tambah_url(sesi, url_baru)
            sesi.commit()
            sesi.refresh(url_baru)
            return _konversi_respons_url(url_baru)
        except IntegrityError:
            sesi.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Alias kustom ini sudah dipakai. Silakan gunakan nama alias lain.",
            )

    # Jalur kedua: membuat kode pendek Base62 otomatis dengan penanganan collision
    for _ in range(MAKS_PERCOBAAN_KODE):
        kode_acak = buat_kode_base62(panjang=6)
        if kode_acak.lower() in KATA_TERLARANG:
            continue

        if url_repository.ambil_url_dari_kode(sesi, kode_acak) is not None:
            continue

        url_baru = Url(
            user_id=pengguna_aktif.id,
            short_code=kode_acak,
            long_url=data.long_url,
            custom_alias=False,
            expires_at=data.expires_at,
            is_active=True,
        )
        try:
            url_repository.tambah_url(sesi, url_baru)
            sesi.commit()
            sesi.refresh(url_baru)
            return _konversi_respons_url(url_baru)
        except IntegrityError:
            # Mengulang pembuatan kode jika terjadi bentrokan bersamaan di database
            sesi.rollback()
            continue

    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Gagal membuat kode tautan unik saat ini. Silakan coba beberapa saat lagi.",
    )


# Mengambil seluruh tautan milik pengguna aktif dengan pagination dan pengurutan
def ambil_daftar_url(
    sesi: Session,
    pengguna_aktif: User,
    halaman: int,
    ukuran: int,
    urut_berdasarkan: str,
    arah: str,
) -> ResponsDaftarUrl:
    daftar_baris, total_data = url_repository.ambil_daftar_url_pengguna(
        sesi=sesi,
        id_pengguna=pengguna_aktif.id,
        halaman=halaman,
        ukuran=ukuran,
        urut_berdasarkan=urut_berdasarkan,
        arah=arah,
    )

    total_halaman = math.ceil(total_data / ukuran) if total_data > 0 else 0
    daftar_item = [
        ItemDaftarUrl(
            short_code=data_url.short_code,
            short_url=_bentuk_url_pendek(data_url.short_code),
            long_url=data_url.long_url,
            created_at=data_url.created_at,
            expires_at=data_url.expires_at,
            is_active=data_url.is_active,
            total_clicks=jumlah_klik,
        )
        for data_url, jumlah_klik in daftar_baris
    ]

    return ResponsDaftarUrl(
        page=halaman,
        size=ukuran,
        total_data=total_data,
        total_halaman=total_halaman,
        items=daftar_item,
    )


# Mengubah URL tujuan milik pengguna lalu menghapus cache lama di Redis
def ubah_url_tujuan(
    sesi: Session,
    pengguna_aktif: User,
    kode_pendek: str,
    data: PermintaanUbahUrl,
) -> ResponsUrl:
    data_url = _ambil_url_milik_pengguna(sesi, kode_pendek, pengguna_aktif.id)
    data_url.long_url = data.long_url
    sesi.commit()
    sesi.refresh(data_url)

    # Menghapus cache agar redirect berikutnya langsung memakai URL tujuan baru
    _hapus_cache_url(kode_pendek)
    return _konversi_respons_url(data_url)


# Menonaktifkan tautan secara soft delete lalu menghapus cache di Redis
def nonaktifkan_url(
    sesi: Session, pengguna_aktif: User, kode_pendek: str
) -> None:
    data_url = _ambil_url_milik_pengguna(sesi, kode_pendek, pengguna_aktif.id)
    data_url.is_active = False
    sesi.commit()

    # Menghapus cache agar tautan nonaktif tidak lagi bisa diarahkan
    _hapus_cache_url(kode_pendek)