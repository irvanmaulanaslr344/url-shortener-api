from pydantic_settings import BaseSettings, SettingsConfigDict


# Menyimpan seluruh pengaturan aplikasi dari file .env
class PengaturanAplikasi(BaseSettings):
    NAMA_APLIKASI: str = "URL Shortener & Analytics API"
    BASE_URL: str = "http://localhost:8000"
    DATABASE_URL: str = "mysql+pymysql://root:@127.0.0.1:3306/url_shortener_db"
    REDIS_URL: str = "redis://127.0.0.1:6379/0"
    REDIS_CACHE_TTL_DETIK: int = 3600
    JWT_SECRET_KEY: str = "ganti-dengan-kunci-rahasia-minimal-32-karakter-acak"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MENIT: int = 15
    REFRESH_TOKEN_EXPIRE_HARI: int = 7
    RATE_LIMIT_MAKS_REQUEST: int = 10
    RATE_LIMIT_JENDELA_DETIK: int = 60

    # Mengarahkan pembacaan konfigurasi ke file .env
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


# Membuat objek pengaturan global untuk dipakai seluruh modul
pengaturan = PengaturanAplikasi()