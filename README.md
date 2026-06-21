# WigglyWoosh Simulated Ecosystem POC

This repository contains a runnable proof of concept for the WigglyWoosh pet-care ecosystem:

- FastAPI backend with Postgres, SQLAlchemy, Alembic, ingestion APIs, fusion rules, and SSE.
- Next.js/Tailwind dashboard for device health, intent telemetry, alerts, feeding history, and manual dispense commands.
- Device simulator for Hub, Tag, and Feeder events.
- Zooglossia stub for deterministic fake intent output.
- ML dataset registry for German Shepherd-focused audio, pose, IMU, vitals, and feeder research.

## Run Locally

Start Postgres:

```powershell
docker compose up -d postgres
```

Start the backend:

```powershell
cd wigglywoosh-backend
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python -m app.seed
uvicorn app.main:app --reload
```

Start the dashboard in a second terminal:

```powershell
cd wigglywoosh-app
npm install
Copy-Item .env.example .env.local
npm run dev
```

Open `http://localhost:3000`.

## Simulator Scenarios

Run these from `wigglywoosh-backend` while the API is running:

```powershell
python scripts/simulate.py normal-day
python scripts/simulate.py hungry-loop
python scripts/simulate.py distress-alert
python scripts/simulate.py feeder-jam
python scripts/simulate.py offline-device
```

The dashboard listens to `/api/events/stream`, so events should appear live within a few seconds.

Hub intent simulator events include model provenance fields:

- `modelName`
- `modelVersion`
- `datasetSource`
- `species`
- `breed`

The default POC provenance is `zooglossia-sim-audio`, `0.1.0`, `DogSpeak_Dataset`, `dog`, and `German Shepherd`.

## ML Data Registry

Dataset and model sourcing notes live in `datasets/registry/ml-data-registry.md`.

Current POC recommendation:

- Use DogSpeak first for German Shepherd-relevant bark audio.
- Use Ultralytics Dog-Pose for practical dog keypoint experiments.
- Use Mendeley dog IMU datasets for collar activity baselines.
- Use vitals studies only as reference guardrails until WigglyWoosh collects Tag sensor data.

## Tests

Backend:

```powershell
cd wigglywoosh-backend
pytest
```

Frontend:

```powershell
cd wigglywoosh-app
npm test
```

## API Surface

- `GET /health`
- `POST /api/ingest/hub-intents`
- `POST /api/ingest/tag-telemetry`
- `POST /api/ingest/feed-events`
- `GET /api/pets/{petId}/dashboard`
- `POST /api/feed/commands`
- `GET /api/events/stream`
