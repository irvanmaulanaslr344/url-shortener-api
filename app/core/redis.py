import redis

from app.core.config import pengaturan

# Membuat klien Redis dengan timeout singkat agar cepat fallback ke MySQL jika Redis mati
klien_redis = redis.Redis.from_url(
    pengaturan.REDIS_URL,
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
)


# Mengembalikan objek klien Redis untuk dipakai di layer service
def ambil_klien_redis() -> redis.Redis:
    return klien_redis


# Mengecek apakah server Redis sedang aktif dan bisa dijangkau
def cek_koneksi_redis() -> bool:
    try:
        return bool(klien_redis.ping())
    except redis.RedisError:
        return False