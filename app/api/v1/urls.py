from typing import Literal

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.dependencies import PenggunaAktif, SesiDb, cek_batas_buat_url
from app.schemas.url import (
    PermintaanBuatUrl,
    PermintaanUbahUrl,
    ResponsDaftarUrl,
    ResponsUrl,
)
from app.services import url_service

# Membuat kelompok rute manajemen tautan dengan prefix /urls
router = APIRouter(prefix="/urls", tags=["Manajemen URL"])


# Endpoint untuk membuat tautan pendek baru dengan batasan 10 request per IP per menit
@router.post(
    "",
    response_model=ResponsUrl,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(cek_batas_buat_url)],
)
def buat_tautan_pendek(
    data: PermintaanBuatUrl,
    pengguna_aktif: PenggunaAktif,
    sesi: SesiDb,
) -> ResponsUrl:
    return url_service.buat_url_pendek(sesi, pengguna_aktif, data)


# Endpoint untuk menampilkan seluruh tautan milik pengguna dengan pagination dan sorting
@router.get(
    "",
    response_model=ResponsDaftarUrl,
    status_code=status.HTTP_200_OK,
)
def lihat_daftar_tautan(
    pengguna_aktif: PenggunaAktif,
    sesi: SesiDb,
    page: int = Query(default=1, ge=1),
    size: int = Query(default=10, ge=1, le=100),
    sort: Literal["created_at", "expires_at", "short_code", "total_clicks"] = Query(
        default="created_at"
    ),
    order: Literal["asc", "desc"] = Query(default="desc"),
) -> ResponsDaftarUrl:
    return url_service.ambil_daftar_url(
        sesi=sesi,
        pengguna_aktif=pengguna_aktif,
        halaman=page,
        ukuran=size,
        urut_berdasarkan=sort,
        arah=order,
    )


# Endpoint untuk memperbarui URL tujuan tanpa mengubah kode pendeknya
@router.patch(
    "/{short_code}",
    response_model=ResponsUrl,
    status_code=status.HTTP_200_OK,
)
def perbarui_tujuan_tautan(
    short_code: str,
    data: PermintaanUbahUrl,
    pengguna_aktif: PenggunaAktif,
    sesi: SesiDb,
) -> ResponsUrl:
    return url_service.ubah_url_tujuan(sesi, pengguna_aktif, short_code, data)


# Endpoint untuk menonaktifkan tautan secara soft delete (mengembalikan HTTP 204)
@router.delete(
    "/{short_code}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def nonaktifkan_tautan(
    short_code: str,
    pengguna_aktif: PenggunaAktif,
    sesi: SesiDb,
) -> Response:
    url_service.nonaktifkan_url(sesi, pengguna_aktif, short_code)
    return Response(status_code=status.HTTP_204_NO_CONTENT)