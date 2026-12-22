from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# Skema data masukan untuk pendaftaran akun baru
class PermintaanDaftar(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    # Memastikan nama tidak kosong atau hanya berisi spasi
    @field_validator("name")
    @classmethod
    def validasi_nama(cls, nilai: str) -> str:
        nama_bersih = nilai.strip()
        if len(nama_bersih) < 2:
            raise ValueError("Nama minimal harus terdiri dari 2 karakter.")
        return nama_bersih

    # Memastikan kata sandi minimal 8 karakter serta mengandung huruf dan angka
    @field_validator("password")
    @classmethod
    def validasi_kekuatan_sandi(cls, nilai: str) -> str:
        ada_huruf = any(karakter.isalpha() for karakter in nilai)
        ada_angka = any(karakter.isdigit() for karakter in nilai)
        if not (ada_huruf and ada_angka):
            raise ValueError("Kata sandi harus mengandung kombinasi huruf dan angka.")
        return nilai


# Skema data masukan untuk login pengguna
class PermintaanMasuk(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


# Skema data masukan untuk memperbarui access token menggunakan refresh token
class PermintaanPerbaruiToken(BaseModel):
    refresh_token: str = Field(min_length=10)


# Skema data masukan opsional saat pengguna logout
class PermintaanKeluar(BaseModel):
    refresh_token: str | None = None


# Skema data profil pengguna yang aman dikirim ke klien tanpa password
class ResponsPengguna(BaseModel):
    id: int
    name: str
    email: EmailStr
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Skema respons pasangan token setelah login atau refresh token berhasil
class ResponsToken(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


# Skema respons pesan sederhana untuk aksi seperti logout
class ResponsPesan(BaseModel):
    pesan: str