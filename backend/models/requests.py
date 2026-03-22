"""Request models for the incident API."""

from pydantic import BaseModel, Field


class IncidentRequest(BaseModel):
    description: str = Field(..., min_length=10, description="Incident description")
    severity: str = Field(default="unknown", description="P1/P2/P3/P4 or unknown")
    service: str = Field(default="unknown", description="Affected service name")
    environment: str = Field(default="production", description="prod/staging/dev")
    additional_context: str = Field(default="", description="Any extra context: logs, error messages, etc.")
