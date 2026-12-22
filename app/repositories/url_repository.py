from sqlalchemy import asc, desc, func, select
from sqlalchemy.orm import Session

from app.models.click import Click
from app.models.url import Url


# Mencari satu data URL berdasarkan kode pendeknya
def ambil_url_dari_kode(sesi: Session, kode_pendek: str) -> Url | None:
    perintah = select(Url).where(Url.short_code == kode_pendek)
    return sesi.scalar(perintah)


# Menyimpan data URL baru ke sesi database sebelum commit
def tambah_url(sesi: Session, data_url: Url) -> Url:
    sesi.add(data_url)
    sesi.flush()
    return data_url


# Mengambil daftar URL milik satu pengguna lengkap dengan jumlah klik dan pagination
def ambil_daftar_url_pengguna(
    sesi: Session,
    id_pengguna: int,
    halaman: int,
    ukuran: int,
    urut_berdasarkan: str,
    arah: str,
) -> tuple[list[tuple[Url, int]], int]:
    # Menghitung total seluruh tautan milik pengguna untuk metadata pagination
    perintah_total = select(func.count(Url.id)).where(Url.user_id == id_pengguna)
    total_data = sesi.scalar(perintah_total) or 0

    # Subquery untuk menghitung total klik tiap URL tanpa memicu error GROUP BY di MySQL/MariaDB
    subquery_klik = (
        select(func.count(Click.id))
        .where(Click.url_id == Url.id)
        .correlate(Url)
        .scalar_subquery()
        .label("total_clicks")
    )

    # Memetakan nama kolom pengurutan yang diperbolehkan agar aman dari manipulasi input
    peta_kolom_urut = {
        "created_at": Url.created_at,
        "expires_at": Url.expires_at,
        "short_code": Url.short_code,
        "total_clicks": subquery_klik,
    }
    kolom_dipilih = peta_kolom_urut.get(urut_berdasarkan, Url.created_at)
    ekspresi_urut = asc(kolom_dipilih) if arah == "asc" else desc(kolom_dipilih)

    # Mengambil data sesuai halaman dan batas ukuran maksimal
    offset = (halaman - 1) * ukuran
    perintah_daftar = (
        select(Url, subquery_klik)
        .where(Url.user_id == id_pengguna)
        .order_by(ekspresi_urut, desc(Url.id))
        .offset(offset)
        .limit(ukuran)
    )
    hasil_baris = list(sesi.execute(perintah_daftar).all())
    daftar_terstruktur = [(baris[0], int(baris[1] or 0)) for baris in hasil_baris]
    return daftar_terstruktur, int(total_data)