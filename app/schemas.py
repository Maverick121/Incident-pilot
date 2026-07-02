from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

IncidentStage = Literal['new', 'triaged', 'meeting_created', 'rca_requested', 'resolved', 'postmortem_generated']


class AlertManagerAlert(BaseModel):
    alertname: str = Field(..., examples=['checkout-latency-high'])
    severity: str = Field(default='SEV-3')
    service: str = Field(default='unknown')
    cluster: str = Field(default='unknown')
    summary: str = Field(default='')
    description: str = Field(default='')


class SlackCommandRequest(BaseModel):
    command: str = Field(..., examples=['/triage'])
    text: str = Field(default='')
    user_name: str = Field(default='Incident Commander')
    channel_name: str = Field(default='#incident-room')
    incident_id: str | None = None
    service: str = Field(default='unknown')
    cluster: str = Field(default='unknown')
    severity: str = Field(default='SEV-3')
    summary: str = Field(default='')


class IncidentCreate(BaseModel):
    title: str
    severity: str = 'SEV-3'
    service: str = 'unknown'
    cluster: str = 'unknown'
    summary: str = ''
    source: str = 'manual'
    commander: str = 'Incident Commander'


class NoteCreate(BaseModel):
    body: str
    actor: str = 'Incident Commander'


class ResolveRequest(BaseModel):
    fix_summary: str
    actor: str = 'Incident Commander'
    close_incident: bool = True


class IncidentOut(BaseModel):
    id: str
    title: str
    severity: str
    status: str
    workflow_stage: str
    source: str
    service: str
    cluster: str
    summary: str
    commander: str
    slack_channel_name: str
    slack_channel_id: str
    zoom_meeting_url: str
    responders: str
    triage_notes: str
    rca_summary: str
    rca_recommendation: str
    postmortem_markdown: str
    created_at: datetime
    updated_at: datetime
    triaged_at: datetime | None
    rca_requested_at: datetime | None
    resolved_at: datetime | None
    postmortem_generated_at: datetime | None


class EvidenceOut(BaseModel):
    id: int
    kind: str
    title: str
    body: str
    created_at: datetime


class TimelineOut(BaseModel):
    id: int
    kind: str
    actor: str
    body: str
    created_at: datetime


class IncidentDetail(IncidentOut):
    evidence_items: list[EvidenceOut]
    timeline_events: list[TimelineOut]


class SlackCommandOut(BaseModel):
    ok: bool
    message: str
    incident_id: str | None = None
    command: str


class PostmortemOut(BaseModel):
    incident_id: str
    markdown: str
