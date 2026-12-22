from datetime import timedelta

import pytest

from app.core.database import waktu_utc_sekarang
from app.core.security import (
    baca_access_token,
    buat_access_token,
    buat_hash_sandi,
    verifikasi_sandi,
)
from app.services.analytics_service import deteksi_jenis_perangkat
from app.utils.base62 import KARAKTER_BASE62, buat_kode_base62
from app.utils.validators import (
    validasi_alias_kustom,
    validasi_url_tujuan,
    validasi_waktu_kedaluwarsa,
)


# Memastikan generator Base62 menghasilkan panjang 6 karakter dengan karakter valid
def test_buat_kode_base62_valid() -> None:
    kode = buat_kode_base62(panjang=6)
    assert len(kode) == 6
    assert all(karakter in KARAKTER_BASE62 for karakter in kode)


# Memastikan validasi URL menerima HTTP/HTTPS dan menolak skema/domain terlarang
def test_validasi_url_tujuan() -> None:
    assert validasi_url_tujuan("https://example.com/halaman") == "https://example.com/halaman"

    with pytest.raises(ValueError):
        validasi_url_tujuan("ftp://example.com/file")

    with pytest.raises(ValueError):
        validasi_url_tujuan("http://localhost:8000/rahasia")


# Memastikan alias kustom menolak karakter ilegal dan kata khusus sistem
def test_validasi_alias_kustom() -> None:
    assert validasi_alias_kustom("promo-2026") == "promo-2026"

    with pytest.raises(ValueError):
        validasi_alias_kustom("promo spasi!")

    with pytest.raises(ValueError):
        validasi_alias_kustom("admin")


# Memastikan waktu kedaluwarsa di masa lalu ditolak
def test_validasi_waktu_kedaluwarsa() -> None:
    waktu_lampau = waktu_utc_sekarang() - timedelta(minutes=5)
    with pytest.raises(ValueError):
        validasi_waktu_kedaluwarsa(waktu_lampau)


# Memastikan hashing sandi Argon2 dan pembacaan JWT berjalan benar
def test_keamanan_argon2_dan_jwt() -> None:
    hash_sandi = buat_hash_sandi("Rahasia123")
    assert verifikasi_sandi("Rahasia123", hash_sandi) is True
    assert verifikasi_sandi("Salah123", hash_sandi) is False

    token = buat_access_token(id_pengguna=42)
    id_terbaca, pesan_error = baca_access_token(token)
    assert id_terbaca == 42
    assert pesan_error is None


# Memastikan deteksi perangkat membedakan desktop, mobile, dan tablet dengan tepat
def test_deteksi_jenis_perangkat() -> None:
    assert deteksi_jenis_perangkat("Mozilla/5.0 (Windows NT 10.0; Win64; x64)") == "desktop"
    assert deteksi_jenis_perangkat("Mozilla/5.0 (Linux; Android 15; Mobile)") == "mobile"
    assert deteksi_jenis_perangkat("Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X)") == "tablet"