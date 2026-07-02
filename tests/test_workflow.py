from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    response = client.get('/healthz')
    assert response.status_code == 200
    assert response.json() == {'ok': True}


def test_slack_driven_workflow():
    triage = client.post(
        '/api/slack/commands',
        json={
            'command': '/triage',
            'user_name': 'Incident Commander',
            'service': 'checkout-api',
            'cluster': 'k3d-incident-pilot',
            'severity': 'SEV-2',
            'summary': 'Checkout latency elevated',
            'text': 'Start triage now',
        },
    )
    assert triage.status_code == 200
    triage_payload = triage.json()
    assert triage_payload['ok'] is True
    incident_id = triage_payload['incident_id']

    detail = client.get(f'/api/incidents/{incident_id}')
    assert detail.status_code == 200
    detail_payload = detail.json()
    assert detail_payload['workflow_stage'] == 'triaged'
    assert detail_payload['zoom_meeting_url']
    assert detail_payload['slack_channel_name']

    rca = client.post('/api/slack/commands', json={'command': '/rca', 'incident_id': incident_id, 'user_name': 'Incident Commander'})
    assert rca.status_code == 200

    detail_payload = client.get(f'/api/incidents/{incident_id}').json()
    assert detail_payload['rca_summary']
    assert len(detail_payload['evidence_items']) >= 1

    postmortem = client.post('/api/slack/commands', json={'command': '/postmortem', 'incident_id': incident_id, 'user_name': 'Incident Commander'})
    assert postmortem.status_code == 200

    resolve = client.post(
        f'/api/incidents/{incident_id}/resolve',
        json={'fix_summary': 'Rolled back the faulty release', 'actor': 'Incident Commander', 'close_incident': True},
    )
    assert resolve.status_code == 200

    final_detail = client.get(f'/api/incidents/{incident_id}').json()
    assert final_detail['status'] in {'resolved', 'postmortem_generated'}
