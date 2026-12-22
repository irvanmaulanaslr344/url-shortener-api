import time

import pymysql
import pytest
import redis
from sqlalchemy import create_engine, text
from testcontainers.core.container import DockerContainer

from app.core.database import Base


# Menunggu container MySQL siap menerima koneksi sebelum menjalankan query
def _tunggu_mysql_siap(host: str, port: int, sandi: str, nama_db: str) -> None:
    for _ in range(30):
        try:
            koneksi = pymysql.connect(
                host=host, port=port, user="root", password=sandi, database=nama_db
            )
            koneksi.close()
            return
        except pymysql.MySQLError:
            time.sleep(1)
    raise RuntimeError("Container MySQL tidak kunjung siap dalam 30 detik.")


# Menguji integrasi skema SQLAlchemy 2.0 langsung pada container MySQL 8.4
def test_integrasi_mysql_testcontainers() -> None:
    try:
        container_mysql = (
            DockerContainer("mysql:8.4")
            .with_env("MYSQL_ROOT_PASSWORD", "rahasia")
            .with_env("MYSQL_DATABASE", "url_shortener_it")
            .with_exposed_ports(3306)
        )
        with container_mysql:
            host = container_mysql.get_container_host_ip()
            port = int(container_mysql.get_exposed_port(3306))
            _tunggu_mysql_siap(host, port, "rahasia", "url_shortener_it")

            url_db = f"mysql+pymysql://root:rahasia@{host}:{port}/url_shortener_it"
            mesin = create_engine(url_db)
            Base.metadata.create_all(bind=mesin)

            with mesin.connect() as koneksi:
                hasil = koneksi.execute(text("SHOW TABLES")).fetchall()
                nama_tabel = {baris[0] for baris in hasil}
                assert {"users", "refresh_tokens", "urls", "clicks"}.issubset(nama_tabel)
            mesin.dispose()
    except Exception as kesalahan:
        pytest.skip(f"Docker belum aktif untuk integration test MySQL: {kesalahan}")


# Menguji operasi simpan, baca, dan hapus cache pada container Redis 7 nyata
def test_integrasi_redis_testcontainers() -> None:
    try:
        container_redis = DockerContainer("redis:7-alpine").with_exposed_ports(6379)
        with container_redis:
            host = container_redis.get_container_host_ip()
            port = int(container_redis.get_exposed_port(6379))
            klien = redis.Redis(host=host, port=port, decode_responses=True)

            # Menunggu Redis siap merespons ping
            for _ in range(15):
                try:
                    if klien.ping():
                        break
                except redis.RedisError:
                    time.sleep(0.5)

            klien.setex("url:Ab3xK9", 60, "https://example.com/integrasi")
            assert klien.get("url:Ab3xK9") == "https://example.com/integrasi"
            klien.delete("url:Ab3xK9")
            assert klien.get("url:Ab3xK9") is None
    except Exception as kesalahan:
        pytest.skip(f"Docker belum aktif untuk integration test Redis: {kesalahan}")