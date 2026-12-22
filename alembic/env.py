from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import pengaturan
from app.core.database import Base

# Memuat semua model tabel agar metadata terbaca oleh autogenerate Alembic
import app.models  # noqa: F401

konfigurasi = context.config

# Mengisi alamat database Alembic dari file .env aplikasi
konfigurasi.set_main_option("sqlalchemy.url", pengaturan.DATABASE_URL)

if konfigurasi.config_file_name is not None:
    fileConfig(konfigurasi.config_file_name)

target_metadata = Base.metadata


# Menjalankan migrasi dalam mode offline tanpa koneksi langsung
def jalankan_migrasi_offline() -> None:
    alamat_db = konfigurasi.get_main_option("sqlalchemy.url")
    context.configure(
        url=alamat_db,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


# Menjalankan migrasi dalam mode online langsung ke MySQL XAMPP
def jalankan_migrasi_online() -> None:
    mesin = engine_from_config(
        konfigurasi.get_section(konfigurasi.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with mesin.connect() as koneksi:
        context.configure(
            connection=koneksi,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    jalankan_migrasi_offline()
else:
    jalankan_migrasi_online()