# Incident Commander Pilot

Slack-driven incident commander workflow for the hackathon:

`/triage` -> create incident, Slack channel, Zoom meeting, notify responders

`/rca` -> run manual RCA using the local mock adapter

`/resolve` -> close the incident

`/postmortem` -> generate the postmortem report

## Run locally

```bash
docker compose up --build
```

Open http://localhost:8000

## Tests

```bash
pytest -q
```

## k3d

```bash
k3d cluster create incident-pilot --agents 1 --servers 1 -p 8081:80@loadbalancer
docker build -t incident-commander-pilot:local .
k3d image import incident-commander-pilot:local -c incident-pilot
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/secret.yaml
kubectl apply -f k8s/pvc.yaml
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
```
