from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, waktu_utc_sekarang

if TYPE_CHECKING:
    from app.models.url import Url


# Model tabel clicks untuk mencatat setiap kunjungan pada URL pendek
class Click(Base):
    __tablename__ = "clicks"
    __table_args__ = (
        # Indeks gabungan untuk mempercepat perhitungan statistik klik harian per URL
        Index("idx_clicks_url_id_clicked_at", "url_id", "clicked_at"),
        {"mysql_engine": "InnoDB"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    url_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("urls.id", ondelete="CASCADE"), index=True, nullable=False
    )
    clicked_at: Mapped[datetime] = mapped_column(
        DateTime, default=waktu_utc_sekarang, index=True, nullable=False
    )
    ip_address: Mapped[str] = mapped_column(String(45), nullable=False)
    user_agent: Mapped[str] = mapped_column(Text, nullable=False)
    referrer: Mapped[str | None] = mapped_column(Text, nullable=True, default=None)
    country: Mapped[str | None] = mapped_column(String(100), nullable=True, default=None)

    # Relasi kembali ke URL yang diklik
    tautan: Mapped["Url"] = relationship(back_populates="daftar_klik")