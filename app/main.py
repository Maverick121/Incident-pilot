from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, selectinload

from .db import SessionLocal, init_db, session_scope
from .integrations_slack import LiveSlackAdapter, MockSlackAdapter
from .integrations_zoom import LiveZoomAdapter, MockZoomAdapter
from .models import Incident
from .postmortem import format_postmortem
from .rca import build_rca_provider
from .schemas import (
    AlertManagerAlert,
    IncidentCreate,
    ResolveRequest,
    SlackCommandOut,
)
from .settings import settings
from .workflow import (
    create_incident,
    generate_postmortem,
    request_rca,
    resolve_incident,
    triage_incident,
)

app = FastAPI(title=settings.app_name)
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

init_db()


def build_slack_adapter():
    if settings.slack_mode.lower() == "live":
        return LiveSlackAdapter(
            bot_token=settings.slack_bot_token,
            default_private_channel=settings.slack_default_private_channel,
        )
    return MockSlackAdapter()


def build_zoom_adapter():
    if settings.zoom_mode.lower() == "live":
        return LiveZoomAdapter(
            account_id=settings.zoom_account_id,
            client_id=settings.zoom_client_id,
            client_secret=settings.zoom_client_secret,
        )
    return MockZoomAdapter()


slack_adapter = build_slack_adapter()
zoom_adapter = build_zoom_adapter()
rca_provider = build_rca_provider(settings.rca_mode, settings.rca_service_url)


def get_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def incident_to_dict(incident: Incident) -> dict:
    return {
        "id": incident.id,
        "title": incident.title,
        "severity": incident.severity,
        "status": incident.status,
        "workflow_stage": incident.workflow_stage,
        "source": incident.source,
        "service": incident.service,
        "cluster": incident.cluster,
        "summary": incident.summary,
        "commander": incident.commander,
        "slack_channel_name": incident.slack_channel_name,
        "slack_channel_id": incident.slack_channel_id,
        "zoom_meeting_url": incident.zoom_meeting_url,
        "zoom_meeting_id": incident.zoom_meeting_id,
        "responders": incident.responders,
        "triage_notes": incident.triage_notes,
        "rca_summary": incident.rca_summary,
        "rca_recommendation": incident.rca_recommendation,
        "postmortem_markdown": incident.postmortem_markdown,
        "created_at": incident.created_at.isoformat(),
        "updated_at": incident.updated_at.isoformat(),
        "triaged_at": incident.triaged_at.isoformat() if incident.triaged_at else None,
        "rca_requested_at": incident.rca_requested_at.isoformat() if incident.rca_requested_at else None,
        "resolved_at": incident.resolved_at.isoformat() if incident.resolved_at else None,
        "postmortem_generated_at": incident.postmortem_generated_at.isoformat() if incident.postmortem_generated_at else None,
    }


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(
        "index.html",
        {"request": request, "app_name": settings.app_name},
    )


@app.get("/api/incidents")
def list_incidents(session: Session = Depends(get_session)):
    incidents = (
        session.execute(
            select(Incident)
            .options(selectinload(Incident.evidence_items), selectinload(Incident.timeline_events))
            .order_by(desc(Incident.created_at))
        )
        .scalars()
        .all()
    )
    return [incident_to_dict(i) for i in incidents]


@app.get("/api/incidents/{incident_id}")
def get_incident(incident_id: str, session: Session = Depends(get_session)):
    incident = (
        session.execute(
            select(Incident)
            .options(selectinload(Incident.evidence_items), selectinload(Incident.timeline_events))
            .where(Incident.id == incident_id)
        )
        .scalars()
        .first()
    )
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")

    return {
        **incident_to_dict(incident),
        "evidence_items": [
            {
                "id": e.id,
                "kind": e.kind,
                "title": e.title,
                "body": e.body,
                "created_at": e.created_at.isoformat(),
            }
            for e in incident.evidence_items
        ],
        "timeline_events": [
            {
                "id": t.id,
                "kind": t.kind,
                "actor": t.actor,
                "body": t.body,
                "created_at": t.created_at.isoformat(),
            }
            for t in incident.timeline_events
        ],
    }


@app.post("/api/alerts/alertmanager")
def create_alert(alert: AlertManagerAlert, session: Session = Depends(get_session)):
    with session_scope() as scoped:
        incident = create_incident(
            scoped,
            {
                "title": alert.alertname,
                "severity": alert.severity,
                "service": alert.service,
                "cluster": alert.cluster,
                "summary": alert.summary or alert.description,
                "source": "alertmanager",
            },
        )
        return {
            "ok": True,
            "incident_id": incident.id,
            "message": "Incident created. Use /triage to start the workflow.",
        }


@app.post("/api/incidents")
def create_manual_incident(payload: IncidentCreate, session: Session = Depends(get_session)):
    with session_scope() as scoped:
        incident = create_incident(
            scoped,
            {
                "title": payload.title,
                "severity": payload.severity,
                "service": payload.service,
                "cluster": payload.cluster,
                "summary": payload.summary,
                "source": payload.source,
                "commander": payload.commander,
            },
        )
        return {"ok": True, "incident_id": incident.id}


@app.post("/api/slack/commands", response_model=SlackCommandOut)
async def slack_commands(request: Request, session: Session = Depends(get_session)):
    content_type = (request.headers.get("content-type") or "").lower()

    if "application/json" in content_type:
        payload = await request.json()
    else:
        form = await request.form()
        payload = dict(form)

    command = str(payload.get("command", "")).strip().lower()
    text = str(payload.get("text", "")).strip()
    actor = str(payload.get("user_name", "Incident Commander")).strip() or "Incident Commander"
    incident_id = str(payload.get("incident_id", "")).strip() or None
    title = str(payload.get("title", "")).strip() or text or "major incident"
    service = str(payload.get("service", "unknown")).strip() or "unknown"
    cluster = str(payload.get("cluster", "unknown")).strip() or "unknown"
    severity = str(payload.get("severity", "SEV-3")).strip() or "SEV-3"
    summary = str(payload.get("summary", "")).strip() or text

    with session_scope() as scoped:
        if command == "/triage":
            if not incident_id:
                incident = create_incident(
                    scoped,
                    {
                        "title": title,
                        "severity": severity,
                        "service": service,
                        "cluster": cluster,
                        "summary": summary,
                        "source": "slack",
                        "commander": actor,
                    },
                )
            else:
                incident = scoped.get(Incident, incident_id)
                if not incident:
                    raise HTTPException(status_code=404, detail="Incident not found")

            triage_incident(
                scoped,
                incident,
                actor=actor,
                text=text,
                slack=slack_adapter,
                zoom=zoom_adapter,
            )
            return SlackCommandOut(
                ok=True,
                message=f"Incident {incident.id} triaged. Zoom and Slack workspace created.",
                incident_id=incident.id,
                command=command,
            )

        if not incident_id:
            raise HTTPException(status_code=400, detail="incident_id is required for this command")

        incident = scoped.get(Incident, incident_id)
        if not incident:
            raise HTTPException(status_code=404, detail="Incident not found")

        if command == "/rca":
            request_rca(scoped, incident, actor=actor, provider=rca_provider)
            return SlackCommandOut(
                ok=True,
                message=f"RCA completed for incident {incident.id}.",
                incident_id=incident.id,
                command=command,
            )

        if command == "/resolve":
            fix_summary = text or "Incident resolved from Slack."
            resolve_incident(
                scoped,
                incident,
                actor=actor,
                fix_summary=fix_summary,
                close_incident=True,
            )
            return SlackCommandOut(
                ok=True,
                message=f"Incident {incident.id} resolved.",
                incident_id=incident.id,
                command=command,
            )

        if command == "/postmortem":
            generate_postmortem(scoped, incident, actor=actor)
            return SlackCommandOut(
                ok=True,
                message=f"Postmortem generated for incident {incident.id}.",
                incident_id=incident.id,
                command=command,
            )

        raise HTTPException(
            status_code=400,
            detail="Unsupported command. Use /triage, /rca, /resolve, or /postmortem",
        )


@app.post("/api/incidents/{incident_id}/triage")
def triage_endpoint(incident_id: str, payload: dict | None = None, session: Session = Depends(get_session)):
    payload = payload or {}
    actor = str(payload.get("actor", "Incident Commander"))
    text = str(payload.get("text", ""))

    with session_scope() as scoped:
        incident = scoped.get(Incident, incident_id)
        if not incident:
            raise HTTPException(status_code=404, detail="Incident not found")

        triage_incident(scoped, incident, actor=actor, text=text, slack=slack_adapter, zoom=zoom_adapter)
        return {"ok": True, "incident_id": incident.id}


@app.post("/api/incidents/{incident_id}/rca")
def rca_endpoint(incident_id: str, payload: dict | None = None, session: Session = Depends(get_session)):
    payload = payload or {}
    actor = str(payload.get("actor", "Incident Commander"))

    with session_scope() as scoped:
        incident = scoped.get(Incident, incident_id)
        if not incident:
            raise HTTPException(status_code=404, detail="Incident not found")

        request_rca(scoped, incident, actor=actor, provider=rca_provider)
        return {"ok": True, "incident_id": incident.id}


@app.post("/api/incidents/{incident_id}/resolve")
def resolve_endpoint(incident_id: str, request: ResolveRequest, session: Session = Depends(get_session)):
    with session_scope() as scoped:
        incident = scoped.get(Incident, incident_id)
        if not incident:
            raise HTTPException(status_code=404, detail="Incident not found")

        resolve_incident(
            scoped,
            incident,
            actor=request.actor,
            fix_summary=request.fix_summary,
            close_incident=request.close_incident,
        )
        return {"ok": True, "incident_id": incident.id}


@app.post("/api/incidents/{incident_id}/postmortem", response_class=PlainTextResponse)
def postmortem_endpoint(incident_id: str, session: Session = Depends(get_session)):
    with session_scope() as scoped:
        incident = (
            scoped.execute(
                select(Incident)
                .options(selectinload(Incident.evidence_items), selectinload(Incident.timeline_events))
                .where(Incident.id == incident_id)
            )
            .scalars()
            .first()
        )
        if not incident:
            raise HTTPException(status_code=404, detail="Incident not found")

        markdown = generate_postmortem(scoped, incident, actor="Incident Commander")
        return markdown


@app.get("/api/incidents/{incident_id}/export", response_class=PlainTextResponse)
def export_endpoint(incident_id: str, session: Session = Depends(get_session)):
    incident = (
        session.execute(
            select(Incident)
            .options(selectinload(Incident.evidence_items), selectinload(Incident.timeline_events))
            .where(Incident.id == incident_id)
        )
        .scalars()
        .first()
    )
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")

    return format_postmortem(incident)