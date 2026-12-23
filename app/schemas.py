from datetime import datetime
import secrets
from typing import Any, Literal, Optional, Self
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.campaigns import split_photons
from app.compute import validate_attenuation_parameters


class JobBase(BaseModel):
    job_type: str
    input_data: Optional[dict[str, Any]] = None


class JobCreate(JobBase):
    @model_validator(mode="after")
    def validate_workload(self) -> Self:
        if self.job_type == "monte_carlo_attenuation":
            validate_attenuation_parameters(self.input_data)
        return self


class JobResponse(JobBase):
    id: int
    status: str
    result: Optional[dict[str, Any]] = None
    error_message: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class CampaignParameters(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    thickness: float = 1.0
    mu: float = 1.0

    @model_validator(mode="after")
    def validate_physics(self) -> Self:
        validate_attenuation_parameters(self.model_dump())
        return self


class CampaignCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: str | None = Field(default=None, max_length=255)
    job_type: Literal["monte_carlo_attenuation"] = "monte_carlo_attenuation"
    params: CampaignParameters = Field(default_factory=CampaignParameters)
    total_photons: int
    n_batches: int
    root_seed: int = Field(default_factory=lambda: secrets.randbits(64), ge=0, lt=2**64)

    @model_validator(mode="after")
    def validate_sizes(self) -> Self:
        split_photons(self.total_photons, self.n_batches)
        return self
