from __future__ import annotations

from .models import Incident


def format_postmortem(incident: Incident) -> str:
    lines: list[str] = []
    lines.append(f'# Postmortem: {incident.title}')
    lines.append('')
    lines.append('## Incident summary')
    lines.append(f'- Incident ID: {incident.id}')
    lines.append(f'- Severity: {incident.severity}')
    lines.append(f'- Status: {incident.status}')
    lines.append(f'- Workflow stage: {incident.workflow_stage}')
    lines.append(f'- Service: {incident.service}')
    lines.append(f'- Cluster: {incident.cluster}')
    lines.append(f'- Commander: {incident.commander}')
    lines.append(f'- Created: {incident.created_at.isoformat()}')
    if incident.triaged_at:
        lines.append(f'- Triaged: {incident.triaged_at.isoformat()}')
    if incident.resolved_at:
        lines.append(f'- Resolved: {incident.resolved_at.isoformat()}')
    if incident.postmortem_generated_at:
        lines.append(f'- Postmortem generated: {incident.postmortem_generated_at.isoformat()}')
    lines.append('')
    lines.append('## Timeline')
    if incident.timeline_events:
        for event in incident.timeline_events:
            lines.append(f'- {event.created_at.isoformat()} [{event.kind}] {event.actor}: {event.body}')
    else:
        lines.append('- No timeline events recorded.')
    lines.append('')
    lines.append('## Triage notes')
    lines.append(incident.triage_notes or 'No triage notes recorded.')
    lines.append('')
    lines.append('## Zoom meeting')
    lines.append(incident.zoom_meeting_url or 'No meeting created.')
    lines.append('')
    lines.append('## RCA')
    if incident.rca_summary:
        lines.append(incident.rca_summary)
        if incident.rca_recommendation:
            lines.append('')
            lines.append(f'Recommendation: {incident.rca_recommendation}')
    else:
        lines.append('RCA was not executed for this incident.')
    lines.append('')
    lines.append('## Evidence')
    if incident.evidence_items:
        for item in incident.evidence_items:
            lines.append(f'- **{item.kind}** — {item.title}: {item.body}')
    else:
        lines.append('- No evidence captured.')
    lines.append('')
    lines.append('## Resolution')
    lines.append(incident.postmortem_markdown if incident.postmortem_markdown else 'Resolution notes not recorded yet.')
    lines.append('')
    lines.append('## Action items')
    lines.append('- Review the incident timeline with the team.')
    lines.append('- Confirm the mitigation is durable.')
    lines.append('- Capture learnings for the SRE agent integration.')
    return '\n'.join(lines)
