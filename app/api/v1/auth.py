from fastapi import APIRouter, status

from app.api.dependencies import PenggunaAktif, SesiDb
from app.schemas.auth import (
    PermintaanDaftar,
    PermintaanKeluar,
    PermintaanMasuk,
    PermintaanPerbaruiToken,
    ResponsPengguna,
    ResponsPesan,
    ResponsToken,
)
from app.services import auth_service

# Membuat kelompok rute autentikasi dengan prefix /auth
router = APIRouter(prefix="/auth", tags=["Autentikasi"])


# Endpoint pendaftaran akun pengguna baru
@router.post(
    "/register",
    response_model=ResponsPengguna,
    status_code=status.HTTP_201_CREATED,
)
def daftar_akun(data: PermintaanDaftar, sesi: SesiDb) -> ResponsPengguna:
    pengguna = auth_service.daftar_pengguna(sesi, data)
    return ResponsPengguna.model_validate(pengguna)


# Endpoint login untuk mendapatkan access token dan refresh token
@router.post(
    "/login",
    response_model=ResponsToken,
    status_code=status.HTTP_200_OK,
)
def masuk_akun(data: PermintaanMasuk, sesi: SesiDb) -> ResponsToken:
    return auth_service.masuk_pengguna(sesi, data)


# Endpoint untuk memperbarui access token dengan rotasi refresh token
@router.post(
    "/refresh",
    response_model=ResponsToken,
    status_code=status.HTTP_200_OK,
)
def perbarui_token(data: PermintaanPerbaruiToken, sesi: SesiDb) -> ResponsToken:
    return auth_service.perbarui_token_sesi(sesi, data.refresh_token)


# Endpoint logout untuk mencabut refresh token milik pengguna aktif
@router.post(
    "/logout",
    response_model=ResponsPesan,
    status_code=status.HTTP_200_OK,
)
def keluar_akun(
    pengguna_aktif: PenggunaAktif,
    sesi: SesiDb,
    data: PermintaanKeluar | None = None,
) -> ResponsPesan:
    token_keluar = data.refresh_token if data is not None else None
    auth_service.keluar_pengguna(sesi, pengguna_aktif.id, token_keluar)
    return ResponsPesan(pesan="Anda berhasil keluar dari akun.")


# Endpoint untuk melihat profil pengguna yang sedang login
@router.get(
    "/me",
    response_model=ResponsPengguna,
    status_code=status.HTTP_200_OK,
)
def lihat_profil_saya(pengguna_aktif: PenggunaAktif) -> ResponsPengguna:
    return ResponsPengguna.model_validate(pengguna_aktif)