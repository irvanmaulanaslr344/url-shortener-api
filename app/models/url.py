from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, waktu_utc_sekarang

if TYPE_CHECKING:
    from app.models.click import Click
    from app.models.user import User


# Model tabel urls untuk menyimpan data tautan pendek dan tujuan aslinya
class Url(Base):
    __tablename__ = "urls"
    __table_args__ = {"mysql_engine": "InnoDB"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    short_code: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    long_url: Mapped[str] = mapped_column(Text, nullable=False)
    custom_alias: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=waktu_utc_sekarang, nullable=False
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=None)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relasi ke pemilik URL dan riwayat klik tautan
    pemilik: Mapped["User"] = relationship(back_populates="daftar_url")
    daftar_klik: Mapped[list["Click"]] = relationship(
        back_populates="tautan", cascade="all, delete-orphan"
    )