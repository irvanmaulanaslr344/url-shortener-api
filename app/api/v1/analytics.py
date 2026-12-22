from fastapi import APIRouter, status

from app.api.dependencies import PenggunaAktif, SesiDb
from app.schemas.analytics import ResponsStatistikUrl
from app.services import analytics_service

# Membuat kelompok rute analitik yang berada di bawah prefix /urls
router = APIRouter(prefix="/urls", tags=["Analitik"])


# Endpoint untuk melihat statistik total klik, klik harian, dan perangkat pengunjung
@router.get(
    "/{short_code}/stats",
    response_model=ResponsStatistikUrl,
    status_code=status.HTTP_200_OK,
)
def lihat_statistik_tautan(
    short_code: str,
    pengguna_aktif: PenggunaAktif,
    sesi: SesiDb,
) -> ResponsStatistikUrl:
    return analytics_service.ambil_statistik_url(sesi, pengguna_aktif, short_code)