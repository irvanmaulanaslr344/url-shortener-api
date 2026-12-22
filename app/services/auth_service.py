from datetime import timedelta

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import pengaturan
from app.core.database import waktu_utc_sekarang
from app.core.security import (
    buat_access_token,
    buat_hash_refresh_token,
    buat_hash_sandi,
    buat_refresh_token_mentah,
    verifikasi_sandi,
)
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.repositories import user_repository
from app.schemas.auth import PermintaanDaftar, PermintaanMasuk, ResponsToken


# Membuat pasangan access token dan refresh token lalu menyimpan hash-nya ke MySQL
def _terbitkan_pasangan_token(sesi: Session, id_pengguna: int) -> ResponsToken:
    access_token = buat_access_token(id_pengguna)
    refresh_token_mentah = buat_refresh_token_mentah()
    waktu_habis_refresh = waktu_utc_sekarang() + timedelta(
        days=pengaturan.REFRESH_TOKEN_EXPIRE_HARI
    )

    catatan_token = RefreshToken(
        user_id=id_pengguna,
        token_hash=buat_hash_refresh_token(refresh_token_mentah),
        expires_at=waktu_habis_refresh,
    )
    user_repository.tambah_refresh_token(sesi, catatan_token)

    return ResponsToken(
        access_token=access_token,
        refresh_token=refresh_token_mentah,
        expires_in=pengaturan.ACCESS_TOKEN_EXPIRE_MENIT * 60,
    )


# Mendaftarkan akun baru dengan pengecekan email unik dan hash Argon2
def daftar_pengguna(sesi: Session, data: PermintaanDaftar) -> User:
    email_bersih = str(data.email).strip().lower()

    # Memastikan email belum pernah dipakai akun lain
    pengguna_ada = user_repository.ambil_pengguna_dari_email(sesi, email_bersih)
    if pengguna_ada is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email ini sudah terdaftar. Silakan gunakan email lain atau langsung masuk.",
        )

    pengguna_baru = User(
        name=data.name,
        email=email_bersih,
        password_hash=buat_hash_sandi(data.password),
    )

    try:
        user_repository.tambah_pengguna(sesi, pengguna_baru)
        sesi.commit()
        sesi.refresh(pengguna_baru)
        return pengguna_baru
    except IntegrityError:
        sesi.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email ini sudah terdaftar. Silakan gunakan email lain.",
        )


# Memverifikasi email dan kata sandi pengguna lalu menerbitkan token sesi
def masuk_pengguna(sesi: Session, data: PermintaanMasuk) -> ResponsToken:
    email_bersih = str(data.email).strip().lower()
    pengguna = user_repository.ambil_pengguna_dari_email(sesi, email_bersih)

    # Menyamakan pesan error email dan sandi agar tidak membocorkan akun terdaftar
    if pengguna is None or not verifikasi_sandi(data.password, pengguna.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email atau kata sandi yang Anda masukkan salah.",
        )

    hasil_token = _terbitkan_pasangan_token(sesi, pengguna.id)
    sesi.commit()
    return hasil_token


# Memperbarui access token dan memutar refresh token lama menjadi token baru
def perbarui_token_sesi(sesi: Session, refresh_token_mentah: str) -> ResponsToken:
    hash_token = buat_hash_refresh_token(refresh_token_mentah)
    token_lama = user_repository.ambil_refresh_token_dari_hash(sesi, hash_token)

    if token_lama is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token pembaruan tidak dikenali. Silakan masuk kembali.",
        )

    if token_lama.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token pembaruan sudah tidak berlaku karena pernah digunakan atau Anda sudah keluar.",
        )

    waktu_sekarang = waktu_utc_sekarang()
    if token_lama.expires_at <= waktu_sekarang:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Masa berlaku sesi Anda sudah habis. Silakan masuk kembali.",
        )

    pengguna = user_repository.ambil_pengguna_dari_id(sesi, token_lama.user_id)
    if pengguna is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Akun pemilik sesi tidak ditemukan.",
        )

    # Mencabut refresh token lama agar tidak bisa dipakai ulang (rotation)
    token_lama.revoked_at = waktu_sekarang
    hasil_token_baru = _terbitkan_pasangan_token(sesi, pengguna.id)
    sesi.commit()
    return hasil_token_baru


# Mencabut refresh token saat pengguna melakukan logout
def keluar_pengguna(
    sesi: Session, id_pengguna: int, refresh_token_mentah: str | None
) -> None:
    waktu_sekarang = waktu_utc_sekarang()

    # Jika refresh token dikirim, cabut token tersebut; jika tidak, cabut seluruh sesi aktif pengguna
    if refresh_token_mentah:
        hash_token = buat_hash_refresh_token(refresh_token_mentah)
        catatan_token = user_repository.ambil_refresh_token_dari_hash(sesi, hash_token)
        if (
            catatan_token is not None
            and catatan_token.user_id == id_pengguna
            and catatan_token.revoked_at is None
        ):
            catatan_token.revoked_at = waktu_sekarang
    else:
        user_repository.cabut_semua_refresh_token_pengguna(
            sesi, id_pengguna, waktu_sekarang
        )

    sesi.commit()