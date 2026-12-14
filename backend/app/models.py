from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Enum, Float, ForeignKey, Index, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def uid() -> str:
    return str(uuid.uuid4())


class SourceType(str, enum.Enum):
    manual = "manual"
    csv = "csv"
    api = "api"


class RunStatus(str, enum.Enum):
    queued = "queued"
    running = "running"
    complete = "complete"
    failed = "failed"


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Workspace(Base, TimestampMixin):
    __tablename__ = "workspaces"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    name: Mapped[str] = mapped_column(String(120))
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True)


class KPI(Base, TimestampMixin):
    __tablename__ = "kpis"
    __table_args__ = (UniqueConstraint("workspace_id", "code"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    code: Mapped[str] = mapped_column(String(80))
    unit: Mapped[str] = mapped_column(String(40), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    frequency: Mapped[str] = mapped_column(String(20), default="daily")
    source_type: Mapped[SourceType] = mapped_column(Enum(SourceType), default=SourceType.manual)
    source_config: Mapped[dict] = mapped_column(JSON, default=dict)
    values: Mapped[list[KPIValue]] = relationship(back_populates="kpi", cascade="all, delete-orphan")


class KPIValue(Base):
    __tablename__ = "kpi_values"
    __table_args__ = (
        UniqueConstraint("workspace_id", "kpi_id", "observed_at"),
        Index("ix_kpi_values_series", "workspace_id", "kpi_id", "observed_at"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    kpi_id: Mapped[str] = mapped_column(ForeignKey("kpis.id", ondelete="CASCADE"), index=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime)
    value: Mapped[float] = mapped_column(Float)
    source: Mapped[SourceType] = mapped_column(Enum(SourceType))
    ingested_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    kpi: Mapped[KPI] = relationship(back_populates="values")


class ForecastConfig(Base, TimestampMixin):
    __tablename__ = "forecast_configs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    target_kpi_id: Mapped[str] = mapped_column(ForeignKey("kpis.id"))
    driver_kpi_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    horizon: Mapped[int] = mapped_column(default=30)
    model_name: Mapped[str] = mapped_column(String(80), default="google/timesfm-3.0-pytorch")
    positive_target: Mapped[bool] = mapped_column(default=True)


class ForecastRun(Base, TimestampMixin):
    __tablename__ = "forecast_runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True)
    config_id: Mapped[str] = mapped_column(ForeignKey("forecast_configs.id", ondelete="CASCADE"), index=True)
    status: Mapped[RunStatus] = mapped_column(Enum(RunStatus), default=RunStatus.queued)
    result: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
