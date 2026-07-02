from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import requests


@dataclass
class RCAResult:
    summary: str
    evidence: list[dict[str, Any]]
    recommendation: str


class RCAProvider:
    def investigate(self, incident: dict[str, Any]) -> RCAResult:
        raise NotImplementedError


class MockRCAProvider(RCAProvider):
    def investigate(self, incident: dict[str, Any]) -> RCAResult:
        title = f"{incident.get('title', '')} {incident.get('summary', '')}".lower()
        service = incident.get('service', 'unknown')
        cluster = incident.get('cluster', 'unknown')

        evidence = [
            {
                'kind': 'metrics',
                'title': f'Golden signal snapshot for {service}',
                'body': 'Latency and error rates are elevated in the alert window with correlated traffic spikes.',
            },
            {
                'kind': 'logs',
                'title': 'Recent error logs',
                'body': f'Cluster {cluster} shows repeated timeout exceptions and upstream retries.',
            },
            {
                'kind': 'kubectl',
                'title': 'Kubernetes health check',
                'body': 'One deployment shows higher restart count and a pod entered CrashLoopBackOff during the alert window.',
            },
        ]

        recommendation = (
            'Suspected capacity pressure or downstream dependency regression. Validate recent deploys, roll back if a new release is involved, and keep stakeholders updated.'
        )

        if any(word in title for word in ['db', 'database', 'postgres', 'mysql']):
            recommendation = 'Evidence points to a datastore bottleneck or connection pool saturation. Check schema changes, connection limits, and pool settings.'
        elif any(word in title for word in ['cache', 'redis']):
            recommendation = 'Evidence points to cache miss amplification or eviction pressure. Check TTLs, memory limits, and downstream fallbacks.'
        elif any(word in title for word in ['deploy', 'release', 'rollback']):
            recommendation = 'Evidence points to a fresh deployment regression. Compare the last known-good build and consider a rollback or feature-flag disablement.'

        return RCAResult(
            summary=f"Manual RCA for {incident.get('title', 'incident')}: correlated metrics, logs, and kubectl signals were found. {recommendation}",
            evidence=evidence,
            recommendation=recommendation,
        )


class HttpRCAProvider(RCAProvider):
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip('/')

    def investigate(self, incident: dict[str, Any]) -> RCAResult:
        response = requests.post(f'{self.base_url}/investigate', json=incident, timeout=30)
        response.raise_for_status()
        payload = response.json()
        return RCAResult(
            summary=payload['summary'],
            evidence=payload.get('evidence', []),
            recommendation=payload.get('recommendation', payload['summary']),
        )


def build_rca_provider(mode: str, base_url: str) -> RCAProvider:
    if mode.lower() == 'http' and base_url:
        return HttpRCAProvider(base_url)
    return MockRCAProvider()
