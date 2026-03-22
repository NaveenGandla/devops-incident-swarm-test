"""Incident API router — SSE streaming endpoint for swarm execution."""

import json
import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from models.requests import IncidentRequest
from services.swarm_runner import run_swarm_with_events

router = APIRouter(prefix="/api")
logger = logging.getLogger(__name__)

# In-memory store (sufficient for demo / 2-hour test)
incident_store: dict[str, dict] = {}


@router.post("/incidents")
async def create_incident(request: IncidentRequest):
    """Submit an incident for analysis. Returns SSE stream of agent progress.

    Each SSE event is a JSON object with:
    - type: agent_start | agent_complete | tool_call | agent_error | swarm_complete
    - agent: agent name (Triage, Diagnostics, Responder, Postmortem)
    - data: agent output / tool result
    - incident_id: unique ID for this run
    - timestamp: ISO 8601
    """
    incident_id = str(uuid.uuid4())[:8]
    logger.info(
        f"incident_id={incident_id} | status=received | "
        f"severity={request.severity} | service={request.service} | "
        f"description={request.description[:80]}"
    )

    async def event_stream():
        full_result = {
            "incident_id": incident_id,
            "status": "running",
            "description": request.description[:120],
            "events": [],
        }

        try:
            async for event in run_swarm_with_events(incident_id, request):
                event_data = event.model_dump()
                full_result["events"].append(event_data)
                logger.info(
                    f"incident_id={incident_id} | agent={event.agent} | type={event.type}"
                )
                yield f"data: {json.dumps(event_data)}\n\n"

            full_result["status"] = "completed"
            complete_event = {
                "type": "swarm_complete",
                "incident_id": incident_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            yield f"data: {json.dumps(complete_event)}\n\n"

        except Exception as e:
            logger.error(f"incident_id={incident_id} | error={e}", exc_info=True)
            error_event = {
                "type": "error",
                "message": str(e),
                "incident_id": incident_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            full_result["status"] = "failed"
            full_result["events"].append(error_event)
            yield f"data: {json.dumps(error_event)}\n\n"

        finally:
            incident_store[incident_id] = full_result

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Incident-ID": incident_id,
        },
    )


@router.get("/incidents/{incident_id}")
async def get_incident(incident_id: str):
    """Retrieve a completed incident result."""
    if incident_id not in incident_store:
        raise HTTPException(status_code=404, detail=f"Incident {incident_id} not found")
    return incident_store[incident_id]


@router.get("/incidents")
async def list_incidents():
    """List all incidents (most recent first)."""
    return {"incidents": list(incident_store.values())[::-1]}
