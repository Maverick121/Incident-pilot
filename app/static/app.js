let incidents = [];
let selectedIncidentId = null;

const incidentListEl = document.getElementById('incident-list');
const incidentDetailEl = document.getElementById('incident-detail');
const refreshBtn = document.getElementById('refresh-btn');
const triageBtn = document.getElementById('triage-btn');
const rcaBtn = document.getElementById('rca-btn');
const resolveBtn = document.getElementById('resolve-btn');
const postmortemBtn = document.getElementById('postmortem-btn');
const exportBtn = document.getElementById('export-btn');
const alertForm = document.getElementById('alert-form');
const slackForm = document.getElementById('slack-form');

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(text || response.statusText);
  }
  const contentType = response.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    return response.json();
  }
  return response.text();
}

function fmt(dt) {
  if (!dt) return '—';
  return new Date(dt).toLocaleString();
}

function escapeHtml(value) {
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function renderEvidence(item) {
  return `<div class="evidence-item"><strong>${escapeHtml(item.kind)}</strong> — ${escapeHtml(item.title)}<br/>${escapeHtml(item.body)}</div>`;
}

function renderTimeline(item) {
  return `<div class="timeline-item"><strong>${escapeHtml(item.actor)}</strong> · ${escapeHtml(item.kind)} · ${fmt(item.created_at)}<br/>${escapeHtml(item.body)}</div>`;
}

function renderIncidents() {
  incidentListEl.innerHTML = '';
  if (incidents.length === 0) {
    incidentListEl.innerHTML = '<p class="meta">No incidents yet. Create one with the webhook or Slack form.</p>';
    return;
  }
  const template = document.getElementById('incident-card-template');
  incidents.forEach((incident) => {
    const node = template.content.cloneNode(true);
    const button = node.querySelector('.incident-card');
    button.classList.toggle('selected', incident.id === selectedIncidentId);
    node.querySelector('.card-title').textContent = `${incident.title} · ${incident.severity}`;
    node.querySelector('.card-meta').textContent = `${incident.workflow_stage} · ${incident.service} · ${fmt(incident.created_at)}`;
    button.addEventListener('click', () => selectIncident(incident.id));
    incidentListEl.appendChild(node);
  });
}

async function loadIncidents() {
  incidents = await api('/api/incidents');
  if (!selectedIncidentId && incidents.length > 0) {
    selectedIncidentId = incidents[0].id;
  }
  renderIncidents();
  if (selectedIncidentId) {
    await loadIncidentDetail(selectedIncidentId);
  }
}

async function loadIncidentDetail(id) {
  selectedIncidentId = id;
  renderIncidents();
  const incident = await api(`/api/incidents/${id}`);
  incidentDetailEl.classList.remove('empty');
  incidentDetailEl.innerHTML = `
    <h3>${escapeHtml(incident.title)}</h3>
    <div class="meta">${escapeHtml(incident.severity)} · ${escapeHtml(incident.workflow_stage)} · ${escapeHtml(incident.service)} · ${escapeHtml(incident.cluster)}</div>
    <div class="kpi-grid">
      <div class="kpi"><div class="label">Created</div><div class="value">${fmt(incident.created_at)}</div></div>
      <div class="kpi"><div class="label">Triaged</div><div class="value">${fmt(incident.triaged_at)}</div></div>
      <div class="kpi"><div class="label">Resolved</div><div class="value">${fmt(incident.resolved_at)}</div></div>
      <div class="kpi"><div class="label">Postmortem</div><div class="value">${fmt(incident.postmortem_generated_at)}</div></div>
    </div>
    <section>
      <h4>Summary</h4>
      <pre>${escapeHtml(incident.summary || 'No summary.')}</pre>
    </section>
    <section>
      <h4>Slack / Zoom</h4>
      <pre>${escapeHtml(`Channel: ${incident.slack_channel_name || '—'}\nZoom: ${incident.zoom_meeting_url || '—'}\nResponders: ${incident.responders || '—'}`)}</pre>
    </section>
    <section>
      <h4>Triage notes</h4>
      <pre>${escapeHtml(incident.triage_notes || 'No triage notes yet.')}</pre>
    </section>
    <section>
      <h4>RCA</h4>
      <pre>${escapeHtml(incident.rca_summary || 'RCA not run yet.')}</pre>
      <pre>${escapeHtml(incident.rca_recommendation || '')}</pre>
    </section>
    <section>
      <h4>Evidence panel</h4>
      <div class="evidence">${(incident.evidence_items || []).map(renderEvidence).join('') || '<div class="evidence-item">No evidence yet.</div>'}</div>
    </section>
    <section>
      <h4>Shared thread</h4>
      <div class="timeline">${(incident.timeline_events || []).map(renderTimeline).join('')}</div>
    </section>
  `;
}

async function selectIncident(id) {
  await loadIncidentDetail(id);
}

refreshBtn.addEventListener('click', loadIncidents);

triageBtn.addEventListener('click', async () => {
  if (!selectedIncidentId) return;
  await api(`/api/incidents/${selectedIncidentId}/triage`, { method: 'POST', body: JSON.stringify({ actor: 'Incident Commander', text: 'Triggered from UI triage button.' }) });
  await loadIncidents();
});

rcaBtn.addEventListener('click', async () => {
  if (!selectedIncidentId) return;
  await api(`/api/incidents/${selectedIncidentId}/rca`, { method: 'POST', body: JSON.stringify({ actor: 'Incident Commander' }) });
  await loadIncidents();
});

resolveBtn.addEventListener('click', async () => {
  if (!selectedIncidentId) return;
  const fix_summary = prompt('Fix summary', 'Rolled back the faulty release and confirmed recovery.');
  if (!fix_summary) return;
  await api(`/api/incidents/${selectedIncidentId}/resolve`, {
    method: 'POST',
    body: JSON.stringify({ fix_summary, actor: 'Incident Commander', close_incident: true }),
  });
  await loadIncidents();
});

postmortemBtn.addEventListener('click', async () => {
  if (!selectedIncidentId) return;
  await api(`/api/incidents/${selectedIncidentId}/postmortem`, { method: 'POST', body: '{}' });
  await loadIncidents();
});

exportBtn.addEventListener('click', async () => {
  if (!selectedIncidentId) return;
  const md = await api(`/api/incidents/${selectedIncidentId}/export`);
  const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `incident-${selectedIncidentId}.md`;
  a.click();
  URL.revokeObjectURL(url);
});

alertForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  const form = new FormData(alertForm);
  const payload = Object.fromEntries(form.entries());
  await api('/api/alerts/alertmanager', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
  await loadIncidents();
});

slackForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  const form = new FormData(slackForm);
  const payload = Object.fromEntries(form.entries());
  const result = await api('/api/slack/commands', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
  if (result.incident_id) {
    selectedIncidentId = result.incident_id;
  }
  await loadIncidents();
});

loadIncidents().catch((err) => {
  incidentDetailEl.innerHTML = `<pre>${escapeHtml(err.message)}</pre>`;
});
