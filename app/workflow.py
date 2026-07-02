from __future__ import annotations

from datetime import datetime, timezone
from json import loads
from typing import Any

from sqlalchemy.orm import Session

from .integrations_slack import MockSlackAdapter, SlackAdapter
from .integrations_zoom import MockZoomAdapter, ZoomAdapter
from .models import EvidenceItem, Incident, TimelineEvent
from .postmortem import format_postmortem
from .rca import RCAProvider
from .settings import settings


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _timeline(session: Session, incident: Incident, kind: str, actor: str, body: str) -> TimelineEvent:
    event = TimelineEvent(incident=incident, kind=kind, actor=actor, body=body)
    session.add(event)
    session.flush()
    return event


def _responder_list(service: str) -> list[str]:
    try:
        mapping = loads(settings.default_responder_map_json)
        responders = mapping.get(service, [])
        if isinstance(responders, list):
            return [str(x) for x in responders]
    except Exception:
        pass
    return []


def create_incident(session: Session, payload: dict[str, Any]) -> Incident:
    incident = Incident(
        title=payload['title'],
        severity=payload.get('severity', 'SEV-3'),
        service=payload.get('service', 'unknown'),
        cluster=payload.get('cluster', 'unknown'),
        summary=payload.get('summary', ''),
        source=payload.get('source', 'manual'),
        commander=payload.get('commander', 'Incident Commander'),
        status='new',
        workflow_stage='new',
    )
    session.add(incident)
    session.flush()
    _timeline(session, incident, 'incident-created', 'System', f"Incident created from {incident.source}. Use /triage to start the workflow.")
    return incident


def triage_incident(
    session: Session,
    incident: Incident,
    actor: str,
    text: str,
    slack: SlackAdapter | None = None,
    zoom: ZoomAdapter | None = None,
) -> Incident:
    slack = slack or MockSlackAdapter()
    zoom = zoom or MockZoomAdapter()
    responders = _responder_list(incident.service)

    channel = slack.create_incident_channel(incident.id, incident.service)
    meeting = zoom.create_meeting(topic=incident.title, agenda=incident.summary or incident.title)

    incident.workflow_stage = 'triaged'
    incident.status = 'triaged'
    incident.slack_channel_name = channel.channel_name
    incident.slack_channel_id = channel.channel_id
    incident.zoom_meeting_url = meeting.url
    incident.responders = ', '.join(responders)
    incident.triaged_at = _now()
    incident.triage_notes = text or f'Triage started by {actor}. Slack channel created and Zoom meeting provisioned.'

    _timeline(session, incident, 'triage', actor, incident.triage_notes)
    _timeline(session, incident, 'slack-channel', 'System', f'Created Slack channel {channel.channel_name}.')
    _timeline(session, incident, 'zoom-meeting', 'System', f'Created Zoom meeting {meeting.url}.')

    if responders:
        slack.invite_responders(channel.channel_id, responders)
        slack.post_message(channel.channel_id, f'Incident {incident.id} triaged by {actor}. Responders notified: {", ".join(responders)}')
        _timeline(session, incident, 'notify', 'System', f'Responders notified: {", ".join(responders)}')
    else:
        slack.post_message(channel.channel_id, f'Incident {incident.id} triaged by {actor}. No responder map was configured for {incident.service}.')
        _timeline(session, incident, 'notify', 'System', f'No responder map configured for {incident.service}.')

    return incident


def request_rca(session: Session, incident: Incident, actor: str, provider: RCAProvider) -> Incident:
    incident.rca_requested_at = _now()
    incident.workflow_stage = 'rca_requested'
    incident.status = 'rca_requested'
    _timeline(session, incident, 'rca-requested', actor, 'RCA was requested manually from Slack.')

    result = provider.investigate(
        {
            'id': incident.id,
            'title': incident.title,
            'severity': incident.severity,
            'service': incident.service,
            'cluster': incident.cluster,
            'summary': incident.summary,
        }
    )

    incident.rca_summary = result.summary
    incident.rca_recommendation = result.recommendation
    for item in result.evidence:
        session.add(
            EvidenceItem(
                incident=incident,
                kind=item.get('kind', 'evidence'),
                title=item.get('title', 'Evidence'),
                body=item.get('body', ''),
            )
        )

    _timeline(session, incident, 'rca', actor, result.summary)
    return incident


def resolve_incident(session: Session, incident: Incident, actor: str, fix_summary: str, close_incident: bool = True) -> Incident:
    incident.postmortem_markdown = fix_summary
    if close_incident:
        incident.workflow_stage = 'resolved'
        incident.status = 'resolved'
        incident.resolved_at = _now()
    else:
        incident.workflow_stage = 'triaged'
        incident.status = 'triaged'
    _timeline(session, incident, 'resolution', actor, fix_summary)
    return incident


def generate_postmortem(session: Session, incident: Incident, actor: str) -> str:
    incident.workflow_stage = 'postmortem_generated'
    incident.status = 'postmortem_generated'
    incident.postmortem_generated_at = _now()
    markdown = format_postmortem(incident)
    incident.postmortem_markdown = markdown
    _timeline(session, incident, 'postmortem', actor, 'Postmortem generated from the incident timeline, RCA, and evidence.')
    return markdown
