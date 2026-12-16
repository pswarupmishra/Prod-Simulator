from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class KPICreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    code: str = Field(min_length=1, max_length=100, pattern=r"^[a-z][a-z0-9_]*$")
    category: str = Field(min_length=1, max_length=100)
    data_type: str = Field(min_length=1, max_length=40)
    unit: str = Field(default="", max_length=40)
    min_value: float | None = None
    max_value: float | None = None
    average_value: float | None = None
    aggregation: str = Field(default="none", max_length=30)
    site: str = Field(default="VJNR", min_length=1, max_length=100)
    process: str = Field(default="Hot Rolling", min_length=1, max_length=100)
    plant: str = Field(default="HSM-2", min_length=1, max_length=100)

    @field_validator("max_value")
    @classmethod
    def max_not_below_min(cls, value, info):
        minimum = info.data.get("min_value")
        if value is not None and minimum is not None and value < minimum:
            raise ValueError("max_value must be greater than or equal to min_value")
        return value


class KPIUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    category: str | None = Field(default=None, min_length=1, max_length=100)
    data_type: str | None = Field(default=None, min_length=1, max_length=40)
    unit: str | None = Field(default=None, max_length=40)
    min_value: float | None = None
    max_value: float | None = None
    average_value: float | None = None


class KPIConfigCreate(BaseModel):
    kind: Literal["category", "data_type", "unit", "site", "process", "plant", "workspace"]
    value: str = Field(max_length=100)
    label: str = Field(min_length=1, max_length=100)


class SimulationVariableConfigCreate(BaseModel):
    max_x: int = Field(ge=1, le=1000)
    max_y: int = Field(ge=1, le=1000)


class KPIMapCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=25, max_length=1000)

    site: str = Field(min_length=1, max_length=100)
    process: str = Field(min_length=1, max_length=100)
    plant: str = Field(min_length=1, max_length=100)
    x_kpi_ids: list[str] = Field(min_length=1)
    y_kpi_ids: list[str] = Field(min_length=1)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 25:
            raise ValueError("Description must contain at least 25 characters")
        return value

    @field_validator("x_kpi_ids", "y_kpi_ids")
    @classmethod
    def unique_kpis(cls, value):
        if len(value) != len(set(value)):
            raise ValueError("KPI selections must be unique")
        return value

    @field_validator("y_kpi_ids")
    @classmethod
    def x_and_y_are_disjoint(cls, value, info):
        if set(value) & set(info.data.get("x_kpi_ids", [])):
            raise ValueError("a KPI cannot be both an X and Y variable")
        return value


class PlanValue(BaseModel):
    value: float
    source: str = "manual"


class ScenarioCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    unit_id: str
    site: str = Field(default="VJNR", min_length=1, max_length=100)
    process: str = Field(default="Hot Rolling", min_length=1, max_length=100)
    plant: str = Field(default="HSM-2", min_length=1, max_length=100)
    set_version: int = 1
    cutoff: date
    history_days: int = Field(default=365, ge=1, le=16000)
    horizon_days: int = Field(default=30, ge=1, le=1000)
    targets: list[str]
    plan: dict[str, dict[date, float | PlanValue]] = Field(default_factory=dict)

    @field_validator("targets")
    @classmethod
    def exactly_three_targets(cls, value):
        if len(value) != 3 or len(set(value)) != 3:
            raise ValueError("exactly three distinct targets are required")
        return value


class ScenarioDefinitionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=25, max_length=1000)

    site: str = Field(min_length=1, max_length=100)
    process: str = Field(min_length=1, max_length=100)
    plant: str = Field(min_length=1, max_length=100)
    kpi_map_version_id: str = Field(min_length=36, max_length=36)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 25:
            raise ValueError("Description must contain at least 25 characters")
        return value


class HistoricalDatasetCreate(BaseModel):
    scenario_definition_id: str = Field(min_length=36, max_length=36)
    description: str = Field(default="", max_length=1000)
    start_date: date
    end_date: date
    interval: Literal["day", "month", "quarter", "year"]
    values: list[dict]
    source: Literal["grid", "csv"] = "grid"

    @field_validator("end_date")
    @classmethod
    def end_not_before_start(cls, value, info):
        start = info.data.get("start_date")
        if start and value < start:
            raise ValueError("end_date must be on or after start_date")
        return value


class SimulationGroupCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=1000)
    site: str = Field(min_length=1, max_length=100)
    process: str = Field(min_length=1, max_length=100)
    plant: str = Field(min_length=1, max_length=100)


class SimulationDefinitionCreate(BaseModel):
    simulation_group_id: str = Field(min_length=36, max_length=36)
    historical_dataset_id: str = Field(min_length=36, max_length=36)
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=1000)


class SimulationConfigurationUpdate(BaseModel):
    number_of_periods: int = Field(ge=1)


class SimulationInputRunCreate(BaseModel):
    values: list[dict]
    name: str = Field(default="", max_length=200)
    description: str = Field(min_length=1, max_length=1000)

    @field_validator("description")
    @classmethod
    def nonblank_description(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Description is required")
        return value.strip()


class RevisionCreate(BaseModel):
    parent_revision_id: str
    name: str | None = None
    targets: list[str] | None = None
    horizon_days: int | None = Field(default=None, ge=1, le=1000)
    plan: dict[str, dict[date, float | PlanValue]] = Field(default_factory=dict)
    warning_acknowledgement: list[str] = Field(default_factory=list)


class RunCreate(BaseModel):
    revision_id: str
    provider: Literal["deterministic", "timesfm3_mlx", "timesfm3_auto", "timesfm3_torch", "vizflow_ai"] = "deterministic"
    settings: dict = Field(default_factory=dict)
    acknowledged_warning_ids: list[str] = Field(default_factory=list)
