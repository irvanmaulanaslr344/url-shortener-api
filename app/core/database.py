from collections.abc import Generator
from datetime import datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import pengaturan

# Membuat mesin koneksi ke MySQL XAMPP dengan pengecekan koneksi otomatis
mesin_database = create_engine(
    pengaturan.DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=3600,
)

# Membuat pembuat sesi transaksi database SQLAlchemy 2.0
PembuatSesi = sessionmaker(
    bind=mesin_database,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


# Kelas dasar untuk seluruh model tabel database
class Base(DeclarativeBase):
    pass


# Menghasilkan waktu UTC saat ini tanpa offset agar seragam dengan DATETIME MySQL
def waktu_utc_sekarang() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# Menyediakan sesi database per request dan menutupnya otomatis setelah selesai
def ambil_sesi_db() -> Generator[Session, None, None]:
    sesi = PembuatSesi()
    try:
        yield sesi
    finally:
        sesi.close()