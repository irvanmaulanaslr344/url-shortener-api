from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, waktu_utc_sekarang

if TYPE_CHECKING:
    from app.models.refresh_token import RefreshToken
    from app.models.url import Url


# Model tabel users untuk menyimpan data akun pengguna
class User(Base):
    __tablename__ = "users"
    __table_args__ = {"mysql_engine": "InnoDB"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=waktu_utc_sekarang, nullable=False
    )

    # Relasi satu pengguna memiliki banyak URL dan refresh token
    daftar_url: Mapped[list["Url"]] = relationship(
        back_populates="pemilik", cascade="all, delete-orphan"
    )
    daftar_refresh_token: Mapped[list["RefreshToken"]] = relationship(
        back_populates="pemilik", cascade="all, delete-orphan"
    )