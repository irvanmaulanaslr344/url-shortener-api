from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.utils.validators import (
    validasi_alias_kustom,
    validasi_url_tujuan,
    validasi_waktu_kedaluwarsa,
)


# Skema data masukan untuk membuat tautan pendek baru
class PermintaanBuatUrl(BaseModel):
    long_url: str = Field(min_length=10, max_length=2048)
    custom_alias: str | None = None
    expires_at: datetime | None = None

    # Memvalidasi format dan keamanan URL tujuan
    @field_validator("long_url")
    @classmethod
    def cek_url_tujuan(cls, nilai: str) -> str:
        return validasi_url_tujuan(nilai)

    # Memvalidasi format alias kustom jika pengguna mengisinya
    @field_validator("custom_alias")
    @classmethod
    def cek_alias_kustom(cls, nilai: str | None) -> str | None:
        if nilai is None or nilai.strip() == "":
            return None
        return validasi_alias_kustom(nilai)

    # Memastikan waktu kedaluwarsa berada di masa depan dalam format UTC
    @field_validator("expires_at")
    @classmethod
    def cek_waktu_kedaluwarsa(cls, nilai: datetime | None) -> datetime | None:
        return validasi_waktu_kedaluwarsa(nilai)


# Skema data masukan untuk mengubah URL tujuan tanpa mengganti kode pendek
class PermintaanUbahUrl(BaseModel):
    long_url: str = Field(min_length=10, max_length=2048)

    # Memvalidasi URL tujuan baru sebelum disimpan
    @field_validator("long_url")
    @classmethod
    def cek_url_tujuan_baru(cls, nilai: str) -> str:
        return validasi_url_tujuan(nilai)


# Skema respons utama saat membuat atau mengubah tautan pendek
class ResponsUrl(BaseModel):
    short_code: str
    short_url: str
    long_url: str
    is_active: bool
    expires_at: datetime | None


# Skema satu baris data tautan pada halaman daftar milik pengguna
class ItemDaftarUrl(BaseModel):
    short_code: str
    short_url: str
    long_url: str
    created_at: datetime
    expires_at: datetime | None
    is_active: bool
    total_clicks: int


# Skema respons halaman daftar tautan beserta informasi pagination
class ResponsDaftarUrl(BaseModel):
    page: int
    size: int
    total_data: int
    total_halaman: int
    items: list[ItemDaftarUrl]