"""Validated inference controls supported by the installed multivariate backend."""

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, StrictBool


class ModelParameters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    max_context_length: int = Field(default=15360, ge=2, le=15360, strict=True)
    use_znorm: StrictBool = False
    use_symmetric_averaging: StrictBool = False
    make_positive: StrictBool = False
    padding_mode: Literal["none", "edge"] = "none"


class PredictionOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    parameters: ModelParameters = Field(default_factory=ModelParameters)
