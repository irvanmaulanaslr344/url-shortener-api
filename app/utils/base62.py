import secrets
import string

# Daftar 62 karakter standar Base62 (angka, huruf kecil, dan huruf besar)
KARAKTER_BASE62 = string.digits + string.ascii_lowercase + string.ascii_uppercase


# Menghasilkan kode pendek acak berbasis Base62 dengan panjang 6 sampai 7 karakter
def buat_kode_base62(panjang: int = 6) -> str:
    return "".join(secrets.choice(KARAKTER_BASE62) for _ in range(panjang))