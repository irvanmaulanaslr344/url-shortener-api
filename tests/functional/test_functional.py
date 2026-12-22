from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

import app.services.analytics_service as modul_analytics
import app.services.url_service as modul_url_service
from app.core.database import waktu_utc_sekarang
from app.models.url import Url
from tests.conftest import RedisTiruan


# Fungsi pembantu untuk mendaftar dan login pengguna uji lalu mengembalikan header Bearer
def _daftar_dan_masuk(
    klien: TestClient, nama: str, email: str, sandi: str = "Rahasia123"
) -> tuple[dict[str, str], str]:
    klien.post("/api/v1/auth/register", json={"name": nama, "email": email, "password": sandi})
    respons_masuk = klien.post(
        "/api/v1/auth/login", json={"email": email, "password": sandi}
    )
    data_token = respons_masuk.json()
    header_auth = {"Authorization": f"Bearer {data_token['access_token']}"}
    return header_auth, data_token["refresh_token"]


# Menguji alur lengkap autentikasi: daftar, email duplikat, login, profil, rotasi refresh, dan logout
def test_alur_autentikasi_lengkap(klien_api: TestClient) -> None:
    respons_daftar = klien_api.post(
        "/api/v1/auth/register",
        json={"name": "Andi", "email": "andi@example.com", "password": "Password123"},
    )
    assert respons_daftar.status_code == 201

    # Memastikan pendaftaran email sama ditolak dengan status 409 ramah awam
    respons_duplikat = klien_api.post(
        "/api/v1/auth/register",
        json={"name": "Andi", "email": "andi@example.com", "password": "Password123"},
    )
    assert respons_duplikat.status_code == 409
    assert respons_duplikat.json()["status"] == "Data Sudah Terdaftar"

    header_auth, refresh_lama = _daftar_dan_masuk(klien_api, "Andi", "andi@example.com", "Password123")

    # Memastikan endpoint profil mengembalikan akun aktif
    respons_profil = klien_api.get("/api/v1/auth/me", headers=header_auth)
    assert respons_profil.status_code == 200
    assert respons_profil.json()["email"] == "andi@example.com"

    # Memastikan rotasi refresh token berhasil dan token lama tidak bisa dipakai ulang
    respons_refresh = klien_api.post(
        "/api/v1/auth/refresh", json={"refresh_token": refresh_lama}
    )
    assert respons_refresh.status_code == 200
    refresh_baru = respons_refresh.json()["refresh_token"]

    respons_pakai_ulang = klien_api.post(
        "/api/v1/auth/refresh", json={"refresh_token": refresh_lama}
    )
    assert respons_pakai_ulang.status_code == 401

    # Memastikan logout mencabut refresh token aktif
    respons_keluar = klien_api.post(
        "/api/v1/auth/logout",
        headers=header_auth,
        json={"refresh_token": refresh_baru},
    )
    assert respons_keluar.status_code == 200
    assert (
        klien_api.post("/api/v1/auth/refresh", json={"refresh_token": refresh_baru}).status_code
        == 401
    )


# Menguji collision handling Base62, alias duplikat, kepemilikan URL, pagination, update, dan soft delete
def test_manajemen_url_dan_kepemilikan(
    klien_api: TestClient, redis_uji: RedisTiruan, monkeypatch: pytest.MonkeyPatch
) -> None:
    header_pemilik, _ = _daftar_dan_masuk(klien_api, "Pemilik", "pemilik@example.com")
    header_orang_lain, _ = _daftar_dan_masuk(klien_api, "Orang Lain", "lain@example.com")

    # Membuat URL dengan alias kustom dan memeriksa bentrokan alias (409)
    respons_buat = klien_api.post(
        "/api/v1/urls",
        headers=header_pemilik,
        json={"long_url": "https://example.com/awal", "custom_alias": "promo-hebat"},
    )
    assert respons_buat.status_code == 201

    respons_alias_sama = klien_api.post(
        "/api/v1/urls",
        headers=header_pemilik,
        json={"long_url": "https://example.com/lain", "custom_alias": "promo-hebat"},
    )
    assert respons_alias_sama.status_code == 409

    # Mensimulasikan collision generator Base62: percobaan pertama bentrok, kedua lolos
    urutan_kode = iter(["promo-hebat", "Ab3xK9"])
    monkeypatch.setattr(modul_url_service, "buat_kode_base62", lambda panjang=6: next(urutan_kode))
    respons_otomatis = klien_api.post(
        "/api/v1/urls",
        headers=header_pemilik,
        json={"long_url": "https://example.com/otomatis"},
    )
    assert respons_otomatis.status_code == 201
    assert respons_otomatis.json()["short_code"] == "Ab3xK9"

    # Memastikan pengguna lain dilarang mengubah atau menghapus URL milik pemilik (403)
    assert (
        klien_api.patch(
            "/api/v1/urls/promo-hebat",
            headers=header_orang_lain,
            json={"long_url": "https://example.com/bajak"},
        ).status_code
        == 403
    )

    # Memastikan update URL menghapus cache lama di Redis
    redis_uji.setex("url:promo-hebat", 3600, "https://example.com/awal")
    respons_ubah = klien_api.patch(
        "/api/v1/urls/promo-hebat",
        headers=header_pemilik,
        json={"long_url": "https://example.com/baru"},
    )
    assert respons_ubah.status_code == 200
    assert redis_uji.get("url:promo-hebat") is None

    # Memastikan daftar URL hanya menampilkan milik pemilik dengan pagination
    respons_daftar = klien_api.get("/api/v1/urls?page=1&size=10", headers=header_pemilik)
    assert respons_daftar.status_code == 200
    assert respons_daftar.json()["total_data"] == 2

    # Memastikan soft delete mengembalikan 204 dan redirect menjadi 410
    assert klien_api.delete("/api/v1/urls/promo-hebat", headers=header_pemilik).status_code == 204
    assert (
        klien_api.get("/promo-hebat", follow_redirects=False).status_code == 410
    )


# Menguji redirect HTTP 302, cache hit/miss, fallback saat Redis mati, kedaluwarsa, dan analitik
def test_redirect_cache_fallback_dan_analitik(
    klien_api: TestClient,
    sesi_uji: Session,
    redis_uji: RedisTiruan,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    header_pemilik, _ = _daftar_dan_masuk(klien_api, "Analis", "analis@example.com")

    respons_buat = klien_api.post(
        "/api/v1/urls",
        headers=header_pemilik,
        json={"long_url": "https://example.com/tujuan", "custom_alias": "uji-klik"},
    )
    assert respons_buat.status_code == 201

    # Kunjungan pertama (cache miss): mengisi Redis dan mencatat klik Mobile
    respons_1 = klien_api.get(
        "/uji-klik",
        headers={"User-Agent": "Mozilla/5.0 (Linux; Android 15; Mobile)"},
        follow_redirects=False,
    )
    assert respons_1.status_code == 302
    assert respons_1.headers["location"] == "https://example.com/tujuan"
    assert redis_uji.get("url:uji-klik") == "https://example.com/tujuan"

    # Kunjungan kedua saat Redis mati (fallback ke MySQL) dengan perangkat Desktop
    redis_uji.simulasi_mati = True
    respons_2 = klien_api.get(
        "/uji-klik",
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
        follow_redirects=False,
    )
    assert respons_2.status_code == 302
    redis_uji.simulasi_mati = False

    # Memastikan kegagalan pencatatan analitik tidak menggagalkan redirect HTTP 302
    monkeypatch.setattr(
        modul_analytics,
        "catat_klik_asinkron",
        lambda *args, **kwargs: None,
    )
    respons_3 = klien_api.get("/uji-klik", follow_redirects=False)
    assert respons_3.status_code == 302

    # Memeriksa statistik total klik, harian, dan rincian perangkat
    respons_stats = klien_api.get("/api/v1/urls/uji-klik/stats", headers=header_pemilik)
    assert respons_stats.status_code == 200
    data_stats = respons_stats.json()
    assert data_stats["total_clicks"] == 2
    assert data_stats["devices"]["mobile"] == 1
    assert data_stats["devices"]["desktop"] == 1
    assert len(data_stats["daily_clicks"]) == 1

    # Memastikan tautan yang sudah kedaluwarsa mengembalikan HTTP 410
    data_url = sesi_uji.query(Url).filter(Url.short_code == "uji-klik").first()
    assert data_url is not None
    data_url.expires_at = waktu_utc_sekarang() - timedelta(minutes=1)
    sesi_uji.commit()
    redis_uji.delete("url:uji-klik")

    assert klien_api.get("/uji-klik", follow_redirects=False).status_code == 410


# Menguji pembatasan rate limit 10 request per IP per menit pada pembuatan URL
def test_rate_limit_buat_url(klien_api: TestClient) -> None:
    header_pemilik, _ = _daftar_dan_masuk(klien_api, "Limit", "limit@example.com")

    # 10 permintaan pertama harus berhasil dibuat
    for nomor in range(10):
        respons = klien_api.post(
            "/api/v1/urls",
            headers=header_pemilik,
            json={"long_url": f"https://example.com/halaman-{nomor}"},
        )
        assert respons.status_code == 201

    # Permintaan ke-11 dalam 1 menit harus ditolak dengan status 429 ramah awam
    respons_ke_11 = klien_api.post(
        "/api/v1/urls",
        headers=header_pemilik,
        json={"long_url": "https://example.com/ke-sebelas"},
    )
    assert respons_ke_11.status_code == 429
    assert respons_ke_11.json()["status"] == "Terlalu Banyak Permintaan"