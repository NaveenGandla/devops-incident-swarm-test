"""Response models for the incident API."""

from pydantic import BaseModel


class AgentEvent(BaseModel):
    type: str
    agent: str
    data: str
    incident_id: str
    timestamp: str
