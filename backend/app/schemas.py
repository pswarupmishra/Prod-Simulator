from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .models import RunStatus, SourceType


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class KPIBase(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    code: str = Field(pattern=r"^[a-z][a-z0-9_]*$", max_length=80)
    unit: str = Field(default="", max_length=40)
    description: str = ""
    frequency: str = Field(default="daily", pattern=r"^(hourly|daily|weekly|monthly)$")
    source_type: SourceType = SourceType.manual
    source_config: dict[str, Any] = Field(default_factory=dict)


class KPICreate(KPIBase):
    pass


class KPIUpdate(BaseModel):
    name: Optional[str] = None
    unit: Optional[str] = None
    description: Optional[str] = None
    frequency: Optional[str] = None
    source_type: Optional[SourceType] = None
    source_config: Optional[dict[str, Any]] = None


class KPIRead(KPIBase, ORMModel):
    id: str
    created_at: datetime


class ValueIn(BaseModel):
    observed_at: datetime
    value: float


class ValueBatch(BaseModel):
    values: list[ValueIn] = Field(min_length=1, max_length=10000)


class ValueRead(ValueIn, ORMModel):
    id: str
    source: SourceType


class APIConnector(BaseModel):
    url: str
    date_path: str = "date"
    value_path: str = "value"
    records_path: str = ""
    headers: dict[str, str] = Field(default_factory=dict)

    @field_validator("url")
    @classmethod
    def https_only(cls, value: str) -> str:
        if not value.startswith("https://"):
            raise ValueError("Only HTTPS API sources are allowed")
        return value


class ForecastConfigCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    target_kpi_id: str
    driver_kpi_ids: list[str] = Field(min_length=1)
    horizon: int = Field(default=30, ge=1, le=1000)
    positive_target: bool = True

    @field_validator("driver_kpi_ids")
    @classmethod
    def unique_drivers(cls, value: list[str]) -> list[str]:
        return list(dict.fromkeys(value))


class FuturePlanRequest(BaseModel):
    target_kpi_id: str
    horizon: int = Field(ge=1, le=1000)
    mode: str = Field(pattern=r"^(forecast|manual|random)$")
    values: list[float] = Field(default_factory=list)

    @field_validator("values")
    @classmethod
    def finite_values(cls, values: list[float]) -> list[float]:
        if any(not float("-inf") < value < float("inf") for value in values):
            raise ValueError("Plan values must be finite")
        return values


class ForecastConfigRead(ForecastConfigCreate, ORMModel):
    id: str
    model_name: str
    created_at: datetime


class ForecastRunRead(ORMModel):
    id: str
    config_id: str
    status: RunStatus
    result: Optional[dict]
    error: Optional[str]
    created_at: datetime
