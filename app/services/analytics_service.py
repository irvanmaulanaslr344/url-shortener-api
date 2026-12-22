import logging
import time

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import PembuatSesi
from app.models.click import Click
from app.models.user import User
from app.repositories import click_repository, url_repository
from app.schemas.analytics import KlikHarian, ResponsStatistikUrl, RincianPerangkat

# Logger untuk mencatat kegagalan penyimpanan klik tanpa mengganggu redirect
pencatat = logging.getLogger(__name__)

# Batas percobaan ulang penyimpanan klik jika database sedang sibuk sesaat
MAKS_PERCOBAAN_KLIK = 3


# Mendeteksi kategori perangkat (tablet, mobile, atau desktop) dari teks user-agent
def deteksi_jenis_perangkat(user_agent: str) -> str:
    teks = (user_agent or "").lower()

    # Memeriksa pola tablet lebih dulu karena beberapa tablet juga memuat kata android
    if any(kata in teks for kata in ("ipad", "tablet", "playbook", "silk")) or (
        "android" in teks and "mobile" not in teks
    ):
        return "tablet"

    # Memeriksa pola ponsel pintar
    if any(
        kata in teks
        for kata in (
            "mobile",
            "iphone",
            "ipod",
            "android",
            "blackberry",
            "opera mini",
            "windows phone",
        )
    ):
        return "mobile"

    return "desktop"


# Mencatat klik secara asynchronous dengan sesi database baru dan retry terbatas
def catat_klik_asinkron(
    kode_pendek: str,
    alamat_ip: str,
    user_agent: str,
    perujuk: str | None,
    negara: str | None,
) -> None:
    for percobaan in range(1, MAKS_PERCOBAAN_KLIK + 1):
        with PembuatSesi() as sesi:
            try:
                data_url = url_repository.ambil_url_dari_kode(sesi, kode_pendek)
                if data_url is None:
                    return

                klik_baru = Click(
                    url_id=data_url.id,
                    ip_address=alamat_ip[:45],
                    user_agent=user_agent or "tidak-diketahui",
                    referrer=perujuk,
                    country=negara[:100] if negara else None,
                )
                click_repository.tambah_klik(sesi, klik_baru)
                sesi.commit()
                return
            except Exception as kesalahan:
                sesi.rollback()
                if percobaan == MAKS_PERCOBAAN_KLIK:
                    pencatat.error(
                        "Gagal mencatat klik untuk %s setelah %d percobaan: %s",
                        kode_pendek,
                        MAKS_PERCOBAAN_KLIK,
                        kesalahan,
                    )
                    return
                time.sleep(0.2)


# Menghitung statistik total klik, klik harian, dan rincian perangkat untuk pemilik URL
def ambil_statistik_url(
    sesi: Session, pengguna_aktif: User, kode_pendek: str
) -> ResponsStatistikUrl:
    data_url = url_repository.ambil_url_dari_kode(sesi, kode_pendek)
    if data_url is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tautan pendek tidak ditemukan.",
        )

    # Memastikan hanya pemilik tautan yang boleh melihat data statistiknya
    if data_url.user_id != pengguna_aktif.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Anda tidak memiliki izin untuk melihat statistik tautan milik pengguna lain.",
        )

    total_klik = click_repository.hitung_total_klik(sesi, data_url.id)
    baris_harian = click_repository.ambil_klik_harian(sesi, data_url.id)
    daftar_user_agent = click_repository.ambil_daftar_user_agent(sesi, data_url.id)

    # Menghitung jumlah kunjungan untuk masing-masing kategori perangkat
    hitung_perangkat = {"mobile": 0, "desktop": 0, "tablet": 0}
    for teks_ua in daftar_user_agent:
        kategori = deteksi_jenis_perangkat(teks_ua)
        hitung_perangkat[kategori] += 1

    daftar_klik_harian = [
        KlikHarian(date=tanggal, clicks=jumlah) for tanggal, jumlah in baris_harian
    ]

    return ResponsStatistikUrl(
        short_code=data_url.short_code,
        total_clicks=total_klik,
        daily_clicks=daftar_klik_harian,
        devices=RincianPerangkat(
            mobile=hitung_perangkat["mobile"],
            desktop=hitung_perangkat["desktop"],
            tablet=hitung_perangkat["tablet"],
        ),
    )