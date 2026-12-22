import re
from datetime import datetime, timezone
from urllib.parse import urlparse

from app.core.database import waktu_utc_sekarang

# Pola regex untuk memastikan alias hanya berisi huruf, angka, dan tanda hubung
POLA_ALIAS_KUSTOM = re.compile(r"^[A-Za-z0-9-]+$")

# Daftar domain terlarang untuk mencegah tautan berbahaya atau redirect berputar
DOMAIN_TERLARANG: set[str] = {
    "localhost",
    "127.0.0.1",
    "0.0.0.0",
    "::1",
    "phishing.test",
    "malware.test",
}

# Daftar kata khusus milik sistem yang tidak boleh dipakai sebagai alias kustom
KATA_TERLARANG: set[str] = {
    "api",
    "auth",
    "urls",
    "docs",
    "redoc",
    "openapi.json",
    "health",
    "admin",
    "login",
    "register",
    "logout",
    "static",
}


# Memeriksa format URL tujuan agar hanya menerima skema HTTP/HTTPS dan bukan domain terlarang
def validasi_url_tujuan(url_tujuan: str) -> str:
    url_bersih = url_tujuan.strip()
    hasil_urai = urlparse(url_bersih)

    if hasil_urai.scheme.lower() not in {"http", "https"}:
        raise ValueError("URL tujuan harus diawali dengan http:// atau https://.")

    nama_host = (hasil_urai.hostname or "").lower()
    if not nama_host or "." not in nama_host:
        raise ValueError("Alamat domain pada URL tujuan tidak valid.")

    # Memeriksa apakah domain persis atau subdomain dari daftar hitam
    for domain_blokir in DOMAIN_TERLARANG:
        if nama_host == domain_blokir or nama_host.endswith(f".{domain_blokir}"):
            raise ValueError("Domain pada URL tujuan tidak diizinkan oleh sistem.")

    return url_bersih


# Memeriksa aturan format dan kata terlarang untuk alias kustom pilihan pengguna
def validasi_alias_kustom(alias: str) -> str:
    alias_bersih = alias.strip()

    if len(alias_bersih) < 3 or len(alias_bersih) > 20:
        raise ValueError("Alias kustom harus terdiri dari 3 sampai 20 karakter.")

    if not POLA_ALIAS_KUSTOM.match(alias_bersih):
        raise ValueError("Alias kustom hanya boleh berisi huruf, angka, dan tanda hubung (-).")

    if alias_bersih.lower() in KATA_TERLARANG:
        raise ValueError("Nama alias ini digunakan oleh sistem. Silakan pilih alias lain.")

    return alias_bersih


# Mengubah waktu kedaluwarsa ke format UTC tanpa zona waktu dan memastikan masih di masa depan
def validasi_waktu_kedaluwarsa(waktu: datetime | None) -> datetime | None:
    if waktu is None:
        return None

    # Mengonversi waktu yang memiliki zona waktu menjadi UTC murni agar sesuai kolom DATETIME MySQL
    if waktu.tzinfo is not None:
        waktu_utc = waktu.astimezone(timezone.utc).replace(tzinfo=None)
    else:
        waktu_utc = waktu

    if waktu_utc <= waktu_utc_sekarang():
        raise ValueError("Waktu kedaluwarsa harus lebih besar dari waktu saat ini (UTC).")

    return waktu_utc