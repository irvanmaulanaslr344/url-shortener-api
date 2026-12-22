import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from jwt.exceptions import ExpiredSignatureError, InvalidTokenError
from pwdlib import PasswordHash

from app.core.config import pengaturan

# Menggunakan algoritma Argon2 bawaan rekomendasi pwdlib untuk hash kata sandi
penghash_sandi = PasswordHash.recommended()


# Mengubah kata sandi asli menjadi hash Argon2 yang aman disimpan di database
def buat_hash_sandi(kata_sandi: str) -> str:
    return penghash_sandi.hash(kata_sandi)


# Mencocokkan kata sandi yang dimasukkan pengguna dengan hash Argon2 di database
def verifikasi_sandi(kata_sandi: str, hash_tersimpan: str) -> bool:
    return penghash_sandi.verify(kata_sandi, hash_tersimpan)


# Membuat JWT access token dengan masa berlaku sesuai pengaturan (15 menit)
def buat_access_token(id_pengguna: int) -> str:
    waktu_sekarang = datetime.now(timezone.utc)
    waktu_kedaluwarsa = waktu_sekarang + timedelta(
        minutes=pengaturan.ACCESS_TOKEN_EXPIRE_MENIT
    )
    muatan = {
        "sub": str(id_pengguna),
        "iat": waktu_sekarang,
        "exp": waktu_kedaluwarsa,
        "tipe": "access",
    }
    return jwt.encode(
        muatan, pengaturan.JWT_SECRET_KEY, algorithm=pengaturan.JWT_ALGORITHM
    )


# Membaca dan memvalidasi JWT access token lalu mengembalikan ID pengguna
def baca_access_token(token: str) -> tuple[int | None, str | None]:
    try:
        muatan = jwt.decode(
            token,
            pengaturan.JWT_SECRET_KEY,
            algorithms=[pengaturan.JWT_ALGORITHM],
        )
        # Memastikan token benar-benar bertipe access dan memiliki ID pengguna
        if muatan.get("tipe") != "access" or "sub" not in muatan:
            return None, "Token akses tidak valid, silakan masuk kembali."
        return int(muatan["sub"]), None
    except ExpiredSignatureError:
        return None, "Sesi login Anda sudah habis, silakan perbarui token atau masuk kembali."
    except (InvalidTokenError, ValueError):
        return None, "Token akses rusak atau tidak dikenali, silakan masuk kembali."


# Menghasilkan refresh token acak yang sulit ditebak untuk pembaruan sesi
def buat_refresh_token_mentah() -> str:
    return secrets.token_urlsafe(48)


# Mengubah refresh token mentah menjadi hash SHA-256 sebelum disimpan ke MySQL
def buat_hash_refresh_token(token_mentah: str) -> str:
    return hashlib.sha256(token_mentah.encode("utf-8")).hexdigest()