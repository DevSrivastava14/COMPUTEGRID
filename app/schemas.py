from datetime import datetime
from typing import Any, Optional, Self
from pydantic import BaseModel, ConfigDict, model_validator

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
