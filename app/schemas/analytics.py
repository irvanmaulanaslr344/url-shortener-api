from pydantic import BaseModel


# Skema jumlah klik untuk satu tanggal tertentu
class KlikHarian(BaseModel):
    date: str
    clicks: int


# Skema pengelompokan jumlah klik berdasarkan jenis perangkat pengunjung
class RincianPerangkat(BaseModel):
    mobile: int
    desktop: int
    tablet: int


# Skema respons lengkap statistik klik untuk satu tautan pendek
class ResponsStatistikUrl(BaseModel):
    short_code: str
    total_clicks: int
    daily_clicks: list[KlikHarian]
    devices: RincianPerangkat