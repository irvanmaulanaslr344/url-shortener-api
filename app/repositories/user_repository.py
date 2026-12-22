from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.refresh_token import RefreshToken
from app.models.user import User


# Mencari satu pengguna berdasarkan alamat email
def ambil_pengguna_dari_email(sesi: Session, email: str) -> User | None:
    perintah = select(User).where(User.email == email)
    return sesi.scalar(perintah)


# Mencari satu pengguna berdasarkan ID unik
def ambil_pengguna_dari_id(sesi: Session, id_pengguna: int) -> User | None:
    perintah = select(User).where(User.id == id_pengguna)
    return sesi.scalar(perintah)


# Menambahkan data pengguna baru ke sesi database sebelum commit
def tambah_pengguna(sesi: Session, pengguna_baru: User) -> User:
    sesi.add(pengguna_baru)
    sesi.flush()
    return pengguna_baru


# Menambahkan catatan refresh token baru ke sesi database
def tambah_refresh_token(sesi: Session, token_baru: RefreshToken) -> RefreshToken:
    sesi.add(token_baru)
    sesi.flush()
    return token_baru


# Mencari data refresh token di database berdasarkan nilai hash-nya
def ambil_refresh_token_dari_hash(
    sesi: Session, hash_token: str
) -> RefreshToken | None:
    perintah = select(RefreshToken).where(RefreshToken.token_hash == hash_token)
    return sesi.scalar(perintah)


# Mencabut seluruh refresh token aktif milik seorang pengguna sekaligus
def cabut_semua_refresh_token_pengguna(
    sesi: Session, id_pengguna: int, waktu_cabut: datetime
) -> None:
    perintah = (
        update(RefreshToken)
        .where(
            RefreshToken.user_id == id_pengguna,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=waktu_cabut)
    )
    sesi.execute(perintah)