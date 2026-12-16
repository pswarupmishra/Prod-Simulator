import enum
import uuid
from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def uuid4() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class RunStatus(str, enum.Enum):
    queued = "queued"
    running = "running"
    completed = "completed"
    failed = "failed"


class KPIDefinition(Base):
    __tablename__ = "kpi_definitions"
    __table_args__ = (UniqueConstraint("unit_id", "set_version", "library_scope_id", "kpi_id", name="uq_kpi_set"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    unit_id: Mapped[str] = mapped_column(String(80), index=True)
    library_scope_id: Mapped[str | None] = mapped_column(ForeignKey("kpi_library_scopes.id"), index=True)
    set_version: Mapped[int] = mapped_column(Integer)
    kpi_id: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(100), default="General", index=True)
    data_type: Mapped[str] = mapped_column(String(40), default="number", index=True)
    engineering_unit: Mapped[str] = mapped_column(String(40))
    lower_bound: Mapped[float | None] = mapped_column(Float)
    upper_bound: Mapped[float | None] = mapped_column(Float)
    average_value: Mapped[float | None] = mapped_column(Float)
    aggregation: Mapped[str] = mapped_column(String(30), default="none")
    formula_dependencies: Mapped[list] = mapped_column(JSON, default=list)


class KPIConfigOption(Base):
    __tablename__ = "kpi_config_options"
    __table_args__ = (
        UniqueConstraint("unit_id", "kind", "value", name="uq_kpi_config_option"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    unit_id: Mapped[str] = mapped_column(String(80), index=True)
    kind: Mapped[str] = mapped_column(String(30), index=True)
    value: Mapped[str] = mapped_column(String(100))
    label: Mapped[str] = mapped_column(String(100))


class SimulationVariableConfig(Base):
    __tablename__ = "simulation_variable_configs"
    __table_args__ = (
        UniqueConstraint("unit_id", "version", name="uq_simulation_variable_config_version"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    unit_id: Mapped[str] = mapped_column(String(80), index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_latest: Mapped[bool] = mapped_column(default=True, index=True)
    max_x: Mapped[int] = mapped_column(Integer)
    max_y: Mapped[int] = mapped_column(Integer)
    created_by: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    edited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class KPILibraryScope(Base):
    __tablename__ = "kpi_library_scopes"
    __table_args__ = (
        UniqueConstraint("unit_id", "workspace", "site", "process", "plant", name="uq_kpi_library_scope"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    unit_id: Mapped[str] = mapped_column(String(80), index=True)
    site: Mapped[str] = mapped_column(String(100), index=True)
    process: Mapped[str] = mapped_column(String(100), index=True)
    plant: Mapped[str] = mapped_column(String(100), index=True)
    workspace: Mapped[str] = mapped_column(String(100), default="Production", server_default="Production", index=True)


class KPIMap(Base):
    __tablename__ = "kpi_maps"
    __table_args__ = (
        UniqueConstraint("map_id", "version", name="uq_kpi_map_version"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    map_id: Mapped[str] = mapped_column(String(36), default=uuid4, index=True)
    library_scope_id: Mapped[str] = mapped_column(
        ForeignKey("kpi_library_scopes.id", ondelete="CASCADE"), index=True
    )
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_latest: Mapped[bool] = mapped_column(default=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(String(1000))
    x_kpi_ids: Mapped[list] = mapped_column(JSON)
    y_kpi_ids: Mapped[list] = mapped_column(JSON)
    content_hash: Mapped[str] = mapped_column(String(64))
    created_by: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    edited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Observation(Base):
    __tablename__ = "observations"
    __table_args__ = (
        UniqueConstraint(
            "unit_id", "kpi_id", "plant_date", "source_revision", name="uq_observation_revision"
        ),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    unit_id: Mapped[str] = mapped_column(String(80), index=True)
    kpi_id: Mapped[str] = mapped_column(String(100), index=True)
    plant_date: Mapped[date] = mapped_column(Date, index=True)
    value: Mapped[float] = mapped_column(Float)
    engineering_unit: Mapped[str] = mapped_column(String(40))
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    source_revision: Mapped[str] = mapped_column(String(100))


class Snapshot(Base):
    __tablename__ = "snapshots"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    unit_id: Mapped[str] = mapped_column(String(80), index=True)
    set_version: Mapped[int] = mapped_column(Integer)
    cutoff: Mapped[date] = mapped_column(Date)
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    history_days: Mapped[int] = mapped_column(Integer)
    observation_ids: Mapped[list] = mapped_column(JSON)
    content_hash: Mapped[str] = mapped_column(String(64), unique=True)


class ScenarioRevision(Base):
    __tablename__ = "scenario_revisions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    parent_revision_id: Mapped[str | None] = mapped_column(ForeignKey("scenario_revisions.id"))
    library_scope_id: Mapped[str | None] = mapped_column(
        ForeignKey("kpi_library_scopes.id"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    snapshot_id: Mapped[str] = mapped_column(ForeignKey("snapshots.id"), index=True)
    ordered_targets: Mapped[list] = mapped_column(JSON)
    horizon_days: Mapped[int] = mapped_column(Integer)
    author: Mapped[str] = mapped_column(String(100))
    version: Mapped[int] = mapped_column(Integer, default=1)
    warning_acknowledgement: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ScenarioDefinition(Base):
    __tablename__ = "scenario_definitions"
    __table_args__ = (UniqueConstraint("scenario_id", "version", name="uq_scenario_definition_version"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    scenario_id: Mapped[str] = mapped_column(String(36), default=uuid4, index=True)
    library_scope_id: Mapped[str] = mapped_column(
        ForeignKey("kpi_library_scopes.id", ondelete="CASCADE"), index=True
    )
    kpi_map_version_id: Mapped[str] = mapped_column(ForeignKey("kpi_maps.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(String(1000))
    version: Mapped[int] = mapped_column(Integer, default=1)
    is_latest: Mapped[bool] = mapped_column(default=True, index=True)
    created_by: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    edited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class HistoricalDataset(Base):
    __tablename__ = "historical_datasets"
    __table_args__ = (UniqueConstraint("dataset_code", name="uq_historical_dataset_code"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    dataset_code: Mapped[str] = mapped_column(String(40), index=True)
    scenario_definition_id: Mapped[str] = mapped_column(
        ForeignKey("scenario_definitions.id", ondelete="CASCADE"), index=True
    )
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    interval: Mapped[str] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(String(1000))
    values: Mapped[list] = mapped_column(JSON)
    source: Mapped[str] = mapped_column(String(20), default="grid")
    created_by: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    edited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SimulationGroup(Base):
    __tablename__ = "simulation_groups"
    __table_args__ = (
        UniqueConstraint("library_scope_id", "name", name="uq_simulation_group_scope_name"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    library_scope_id: Mapped[str] = mapped_column(
        ForeignKey("kpi_library_scopes.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(String(1000), default="")
    created_by: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    edited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SimulationDefinition(Base):
    __tablename__ = "simulation_definitions"
    __table_args__ = (
        UniqueConstraint("simulation_group_id", "name", name="uq_simulation_group_name"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    simulation_group_id: Mapped[str] = mapped_column(
        ForeignKey("simulation_groups.id", ondelete="CASCADE"), index=True
    )
    historical_dataset_id: Mapped[str] = mapped_column(
        ForeignKey("historical_datasets.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(String(1000), default="")
    position: Mapped[int] = mapped_column(Integer, default=0)
    configuration: Mapped[dict] = mapped_column(JSON, default=dict)
    is_archived: Mapped[bool] = mapped_column(default=False)
    created_by: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    edited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SimulationInputRun(Base):
    __tablename__ = "simulation_input_runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    run_code: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200), default="")
    description: Mapped[str] = mapped_column(String(1000), default="")
    simulation_id: Mapped[str] = mapped_column(ForeignKey("simulation_definitions.id", ondelete="CASCADE"), index=True)
    historical_dataset_id: Mapped[str] = mapped_column(ForeignKey("historical_datasets.id"))
    interval: Mapped[str] = mapped_column(String(20))
    number_of_periods: Mapped[int] = mapped_column(Integer)
    values: Mapped[list] = mapped_column(JSON)
    created_by: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SimulationRunPrediction(Base):
    __tablename__ = "simulation_run_predictions"
    __table_args__ = (UniqueConstraint("input_run_id", "request_key", name="uq_prediction_request"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    prediction_code: Mapped[str] = mapped_column(String(60), unique=True)
    request_key: Mapped[str | None] = mapped_column(String(100), nullable=True)
    input_run_id: Mapped[str] = mapped_column(ForeignKey("simulation_input_runs.id", ondelete="CASCADE"), index=True)
    values: Mapped[list] = mapped_column(JSON)
    manifest: Mapped[dict] = mapped_column(JSON)
    created_by: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PlanCell(Base):
    __tablename__ = "plan_cells"
    __table_args__ = (UniqueConstraint("revision_id", "kpi_id", "plant_date", name="uq_plan_cell"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    revision_id: Mapped[str] = mapped_column(
        ForeignKey("scenario_revisions.id", ondelete="CASCADE"), index=True
    )
    kpi_id: Mapped[str] = mapped_column(String(100))
    plant_date: Mapped[date] = mapped_column(Date)
    value: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(30), default="manual")


class Run(Base):
    __tablename__ = "runs"
    __table_args__ = (UniqueConstraint("caller", "idempotency_key", name="uq_run_idempotency"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    revision_id: Mapped[str] = mapped_column(ForeignKey("scenario_revisions.id"), index=True)
    caller: Mapped[str] = mapped_column(String(100))
    idempotency_key: Mapped[str] = mapped_column(String(200))
    request_hash: Mapped[str] = mapped_column(String(64))
    provider: Mapped[str] = mapped_column(String(60))
    provider_manifest: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[RunStatus] = mapped_column(Enum(RunStatus), default=RunStatus.queued, index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    claim_token: Mapped[str | None] = mapped_column(String(36))
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_code: Mapped[str | None] = mapped_column(String(80))
    error_detail: Mapped[str | None] = mapped_column(Text)


class Forecast(Base):
    __tablename__ = "forecasts"
    __table_args__ = (UniqueConstraint("run_id", "target_id", "plant_date", name="uq_forecast"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    target_id: Mapped[str] = mapped_column(String(100))
    plant_date: Mapped[date] = mapped_column(Date)
    point: Mapped[float] = mapped_column(Float)
    quantiles: Mapped[dict | None] = mapped_column(JSON)
