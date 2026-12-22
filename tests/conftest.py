from collections.abc import Generator

import pymysql
import pytest
import redis
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

import app.api.dependencies as modul_dependencies
import app.services.analytics_service as modul_analytics
import app.services.redirect_service as modul_redirect
import app.services.url_service as modul_url
from app.core.config import pengaturan
from app.core.database import Base, ambil_sesi_db
from app.main import app


# Kelas tiruan Redis di memori untuk menguji cache dan rate limit tanpa mengubah Redis asli
class RedisTiruan:
    def __init__(self) -> None:
        self.penyimpanan: dict[str, str] = {}
        self.masa_berlaku: dict[str, int] = {}
        self.simulasi_mati: bool = False

    # Mengambil nilai cache atau memicu error jika simulasi Redis mati aktif
    def get(self, kunci: str) -> str | None:
        if self.simulasi_mati:
            raise redis.ConnectionError("Simulasi Redis sedang mati")
        return self.penyimpanan.get(kunci)

    # Menyimpan nilai cache beserta TTL-nya
    def setex(self, kunci: str, ttl_detik: int, nilai: str) -> bool:
        if self.simulasi_mati:
            raise redis.ConnectionError("Simulasi Redis sedang mati")
        self.penyimpanan[kunci] = nilai
        self.masa_berlaku[kunci] = ttl_detik
        return True

    # Menghapus kunci cache tertentu
    def delete(self, kunci: str) -> int:
        if self.simulasi_mati:
            raise redis.ConnectionError("Simulasi Redis sedang mati")
        self.masa_berlaku.pop(kunci, None)
        return 1 if self.penyimpanan.pop(kunci, None) is not None else 0

    # Menambah penghitung rate limit sebesar 1
    def incr(self, kunci: str) -> int:
        if self.simulasi_mati:
            raise redis.ConnectionError("Simulasi Redis sedang mati")
        nilai_baru = int(self.penyimpanan.get(kunci, "0")) + 1
        self.penyimpanan[kunci] = str(nilai_baru)
        return nilai_baru

    # Menyimpan masa berlaku penghitung rate limit
    def expire(self, kunci: str, detik: int) -> bool:
        if self.simulasi_mati:
            raise redis.ConnectionError("Simulasi Redis sedang mati")
        self.masa_berlaku[kunci] = detik
        return True

    # Membaca sisa waktu berlaku kunci
    def ttl(self, kunci: str) -> int:
        if self.simulasi_mati:
            raise redis.ConnectionError("Simulasi Redis sedang mati")
        return self.masa_berlaku.get(kunci, -1)


# Membuat database uji url_shortener_test di MySQL XAMPP sekali per sesi pytest
@pytest.fixture(scope="session")
def mesin_db_uji():
    url_asli = make_url(pengaturan.DATABASE_URL)
    nama_db_uji = "url_shortener_test"

    koneksi = pymysql.connect(
        host=url_asli.host or "127.0.0.1",
        port=url_asli.port or 3306,
        user=url_asli.username or "root",
        password=url_asli.password or "",
    )
    with koneksi.cursor() as kursor:
        kursor.execute(
            f"CREATE DATABASE IF NOT EXISTS {nama_db_uji} "
            "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
    koneksi.close()

    url_uji = url_asli.set(database=nama_db_uji)
    mesin = create_engine(url_uji, pool_pre_ping=True)
    Base.metadata.drop_all(bind=mesin)
    Base.metadata.create_all(bind=mesin)
    yield mesin
    Base.metadata.drop_all(bind=mesin)
    mesin.dispose()


# Menyediakan sesi database uji bersih untuk setiap fungsi pengujian
@pytest.fixture()
def sesi_uji(mesin_db_uji) -> Generator[Session, None, None]:
    Base.metadata.drop_all(bind=mesin_db_uji)
    Base.metadata.create_all(bind=mesin_db_uji)
    PembuatSesiUji = sessionmaker(
        bind=mesin_db_uji, autoflush=False, autocommit=False, expire_on_commit=False
    )
    sesi = PembuatSesiUji()
    try:
        yield sesi
    finally:
        sesi.close()


# Menyediakan Redis tiruan dan mengalihkan seluruh modul ke klien tiruan tersebut
@pytest.fixture()
def redis_uji(monkeypatch: pytest.MonkeyPatch) -> RedisTiruan:
    klien_tiruan = RedisTiruan()
    monkeypatch.setattr(modul_dependencies, "ambil_klien_redis", lambda: klien_tiruan)
    monkeypatch.setattr(modul_redirect, "ambil_klien_redis", lambda: klien_tiruan)
    monkeypatch.setattr(modul_url, "ambil_klien_redis", lambda: klien_tiruan)
    return klien_tiruan


# Menyediakan TestClient FastAPI yang sudah terhubung ke database uji dan Redis tiruan
@pytest.fixture()
def klien_api(
    mesin_db_uji,
    sesi_uji: Session,
    redis_uji: RedisTiruan,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[TestClient, None, None]:
    PembuatSesiUji = sessionmaker(
        bind=mesin_db_uji, autoflush=False, autocommit=False, expire_on_commit=False
    )

    # Mengganti sesi database endpoint dan background task agar memakai database uji
    def ganti_sesi_db() -> Generator[Session, None, None]:
        sesi = PembuatSesiUji()
        try:
            yield sesi
        finally:
            sesi.close()

    app.dependency_overrides[ambil_sesi_db] = ganti_sesi_db
    monkeypatch.setattr(modul_analytics, "PembuatSesi", PembuatSesiUji)

    with TestClient(app) as klien:
        yield klien

    app.dependency_overrides.clear()