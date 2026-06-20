from datetime import datetime
from sqlalchemy import String, Integer, Boolean, DateTime, ForeignKey, Index
from sqlalchemy.dialects.mysql import LONGTEXT as Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class ApiClient(Base):
    __tablename__ = "api_clients"

    id:           Mapped[int]      = mapped_column(Integer, primary_key=True)
    name:         Mapped[str]      = mapped_column(String(100), nullable=False)
    api_key_hash: Mapped[str]      = mapped_column(String(64), unique=True, nullable=False)
    is_active:    Mapped[bool]     = mapped_column(Boolean, default=True, nullable=False)
    created_at:   Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    jobs: Mapped[list["AnalysisJob"]] = relationship("AnalysisJob", back_populates="client")


class AnalysisJob(Base):
    __tablename__ = "analysis_jobs"
    __table_args__ = (
        Index("ix_analysis_jobs_client_id",  "client_id"),
        Index("ix_analysis_jobs_status",     "status"),
        Index("ix_analysis_jobs_created_at", "created_at"),
    )

    id:          Mapped[str]           = mapped_column(String(36), primary_key=True)
    client_id:   Mapped[int]           = mapped_column(ForeignKey("api_clients.id"), nullable=False)
    status:      Mapped[str]           = mapped_column(String(20), default="pending", nullable=False)
    source_type: Mapped[str]           = mapped_column(String(10), nullable=False)
    source_url:  Mapped[str | None]    = mapped_column(Text)
    title:       Mapped[str | None]    = mapped_column(String(255))
    result_json: Mapped[str | None]    = mapped_column(Text)
    error:       Mapped[str | None]    = mapped_column(Text)
    created_at:  Mapped[datetime]      = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at:  Mapped[datetime|None] = mapped_column(DateTime, onupdate=datetime.utcnow)

    client: Mapped["ApiClient"] = relationship("ApiClient", back_populates="jobs")
