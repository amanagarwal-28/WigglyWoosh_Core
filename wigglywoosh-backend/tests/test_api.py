from datetime import datetime, timezone

from app.seed import DEMO_FEEDER_ID, DEMO_HUB_ID, DEMO_PET_ID, DEMO_TAG_ID
from tests.conftest import client


def ts() -> str:
    return datetime.now(timezone.utc).isoformat()


def test_health() -> None:
    response = client().get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_nullable_biometrics_and_dashboard() -> None:
    c = client()
    response = c.post(
        "/api/ingest/tag-telemetry",
        json={
            "deviceId": DEMO_TAG_ID,
            "petId": DEMO_PET_ID,
            "activityClass": "rest",
            "hrBpm": None,
            "spo2Pct": None,
            "batteryPct": 88,
            "timestampUtc": ts(),
        },
    )
    assert response.status_code == 200
    dashboard = c.get(f"/api/pets/{DEMO_PET_ID}/dashboard").json()
    assert dashboard["latestTelemetry"]["hr_bpm"] is None


def test_hungry_fusion_creates_command() -> None:
    c = client()
    c.post(
        "/api/ingest/tag-telemetry",
        json={
            "deviceId": DEMO_TAG_ID,
            "petId": DEMO_PET_ID,
            "activityClass": "walk",
            "hrBpm": 84,
            "spo2Pct": 98,
            "batteryPct": 91,
            "timestampUtc": ts(),
        },
    )
    response = c.post(
        "/api/ingest/hub-intents",
        json={
            "deviceId": DEMO_HUB_ID,
            "petId": DEMO_PET_ID,
            "intentClass": "Hungry",
            "confidence": 0.92,
            "timestampUtc": ts(),
            "audioSegmentId": "local-ring-1",
            "snrScore": 23,
            "modelName": "zooglossia-sim-audio",
            "modelVersion": "0.1.0",
            "datasetSource": "DogSpeak_Dataset",
            "species": "dog",
            "breed": "German Shepherd",
        },
    )
    assert response.status_code == 200
    assert response.json()["fusion"][0]["type"] == "command"
    dashboard = c.get(f"/api/pets/{DEMO_PET_ID}/dashboard").json()
    assert dashboard["latestIntent"]["dataset_source"] == "DogSpeak_Dataset"
    assert dashboard["latestIntent"]["breed"] == "German Shepherd"


def test_distress_fusion_creates_alert() -> None:
    c = client()
    c.post(
        "/api/ingest/tag-telemetry",
        json={
            "deviceId": DEMO_TAG_ID,
            "petId": DEMO_PET_ID,
            "activityClass": "rest",
            "hrBpm": 116,
            "spo2Pct": 97,
            "batteryPct": 89,
            "timestampUtc": ts(),
        },
    )
    response = c.post(
        "/api/ingest/hub-intents",
        json={
            "deviceId": DEMO_HUB_ID,
            "petId": DEMO_PET_ID,
            "intentClass": "Pain",
            "confidence": 0.88,
            "timestampUtc": ts(),
            "audioSegmentId": "local-ring-2",
            "snrScore": 24,
        },
    )
    assert response.status_code == 200
    assert response.json()["fusion"][0]["type"] == "alert"


def test_manual_feed_limits() -> None:
    c = client()
    too_large = c.post(
        "/api/feed/commands",
        json={"petId": DEMO_PET_ID, "feederId": DEMO_FEEDER_ID, "portionG": 200, "trigger": "manual"},
    )
    assert too_large.status_code == 422

    valid = c.post(
        "/api/feed/commands",
        json={"petId": DEMO_PET_ID, "feederId": DEMO_FEEDER_ID, "portionG": 45, "trigger": "manual"},
    )
    assert valid.status_code == 200
    assert valid.json()["status"] == "queued"


def test_feeder_jam_blocks_commands() -> None:
    c = client()
    c.post(
        "/api/ingest/feed-events",
        json={
            "deviceId": DEMO_FEEDER_ID,
            "petId": DEMO_PET_ID,
            "eventType": "jam",
            "timestampUtc": ts(),
            "status": "JAM_FAULT",
        },
    )
    blocked = c.post(
        "/api/feed/commands",
        json={"petId": DEMO_PET_ID, "feederId": DEMO_FEEDER_ID, "portionG": 40, "trigger": "manual"},
    )
    assert blocked.status_code == 200
    assert blocked.json()["status"] == "blocked"
