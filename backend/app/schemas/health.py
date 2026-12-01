from datetime import datetime
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Health check response schema."""

    status: str = Field(default="healthy", description="Service operational status")
    version: str = Field(..., description="API software version")
    timestamp: datetime = Field(..., description="UTC server timestamp")
    environment: str = Field(..., description="Runtime environment")
