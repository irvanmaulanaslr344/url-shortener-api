from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.click import Click


# Menambahkan satu catatan kunjungan klik baru ke sesi database
def tambah_klik(sesi: Session, data_klik: Click) -> Click:
    sesi.add(data_klik)
    sesi.flush()
    return data_klik


# Menghitung total seluruh klik yang tercatat untuk satu ID URL
def hitung_total_klik(sesi: Session, id_url: int) -> int:
    perintah = select(func.count(Click.id)).where(Click.url_id == id_url)
    return int(sesi.scalar(perintah) or 0)


# Mengambil jumlah klik per hari yang diurutkan dari tanggal terlama ke terbaru
def ambil_klik_harian(sesi: Session, id_url: int) -> list[tuple[str, int]]:
    kolom_tanggal = func.date(Click.clicked_at)
    perintah = (
        select(kolom_tanggal, func.count(Click.id))
        .where(Click.url_id == id_url)
        .group_by(kolom_tanggal)
        .order_by(kolom_tanggal.asc())
    )
    hasil_baris = sesi.execute(perintah).all()
    return [(str(baris[0]), int(baris[1])) for baris in hasil_baris]


# Mengambil seluruh teks user-agent dari klik sebuah URL untuk deteksi perangkat
def ambil_daftar_user_agent(sesi: Session, id_url: int) -> list[str]:
    perintah = select(Click.user_agent).where(Click.url_id == id_url)
    return list(sesi.scalars(perintah).all())