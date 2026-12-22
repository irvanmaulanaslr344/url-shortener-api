from fastapi import APIRouter, BackgroundTasks, Request, status
from fastapi.responses import RedirectResponse

from app.api.dependencies import SesiDb, ambil_ip_klien
from app.services import analytics_service, redirect_service

# Membuat router khusus untuk mengarahkan kode pendek ke URL tujuan
router = APIRouter(tags=["Redirect"])


# Endpoint publik untuk mengarahkan pengunjung dengan HTTP 302 dan mencatat klik di latar belakang
@router.get(
    "/{short_code}",
    status_code=status.HTTP_302_FOUND,
)
def arahkan_tautan_pendek(
    short_code: str,
    request: Request,
    tugas_latar: BackgroundTasks,
    sesi: SesiDb,
) -> RedirectResponse:
    url_tujuan = redirect_service.ambil_tujuan_redirect(sesi, short_code)

    # Mengambil informasi pengunjung dari header untuk dicatat secara asynchronous
    alamat_ip = ambil_ip_klien(request)
    user_agent = request.headers.get("user-agent", "tidak-diketahui")
    perujuk = request.headers.get("referer")
    negara = request.headers.get("cf-ipcountry") or request.headers.get("x-country-code")

    # Menjadwalkan pencatatan klik setelah respons HTTP 302 dikirim ke browser pengunjung
    tugas_latar.add_task(
        analytics_service.catat_klik_asinkron,
        short_code,
        alamat_ip,
        user_agent,
        perujuk,
        negara,
    )

    # Mencegah browser menyimpan cache redirect agar perubahan atau penonaktifan segera berlaku
    return RedirectResponse(
        url=url_tujuan,
        status_code=status.HTTP_302_FOUND,
        headers={"Cache-Control": "no-store"},
    )