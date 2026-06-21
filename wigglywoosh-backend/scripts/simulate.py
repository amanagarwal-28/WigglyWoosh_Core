import argparse
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.seed import DEMO_FEEDER_ID, DEMO_HUB_ID, DEMO_PET_ID, DEMO_TAG_ID


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Simulator:
    def __init__(self, api_url: str) -> None:
        self.api_url = api_url.rstrip("/")

    def post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        response = httpx.post(f"{self.api_url}{path}", json=payload, timeout=10)
        response.raise_for_status()
        return response.json()

    def tag(self, activity: str = "walk", hr: int | None = 86) -> dict[str, Any]:
        return self.post(
            "/api/ingest/tag-telemetry",
            {
                "deviceId": DEMO_TAG_ID,
                "petId": DEMO_PET_ID,
                "activityClass": activity,
                "hrBpm": hr,
                "spo2Pct": 98,
                "accel": {"x": round(random.uniform(-0.2, 0.2), 2), "y": 0.1, "z": 1.0},
                "batteryPct": random.randint(72, 96),
                "timestampUtc": now(),
            },
        )

    def intent(self, intent_class: str, confidence: float = 0.86) -> dict[str, Any]:
        return self.post(
            "/api/ingest/hub-intents",
            {
                "deviceId": DEMO_HUB_ID,
                "petId": DEMO_PET_ID,
                "intentClass": intent_class,
                "confidence": confidence,
                "timestampUtc": now(),
                "audioSegmentId": f"local-ring-{int(time.time())}",
                "snrScore": 22.5,
                "modelName": "zooglossia-sim-audio",
                "modelVersion": "0.1.0",
                "datasetSource": "DogSpeak_Dataset",
                "species": "dog",
                "breed": "German Shepherd",
            },
        )

    def feed_event(self, event_type: str, **extra: Any) -> dict[str, Any]:
        payload = {
            "deviceId": DEMO_FEEDER_ID,
            "petId": DEMO_PET_ID,
            "eventType": event_type,
            "timestampUtc": now(),
        }
        payload.update(extra)
        return self.post("/api/ingest/feed-events", payload)

    def normal_day(self) -> None:
        self.feed_event("heartbeat", status="online")
        for activity, hr in [("rest", 78), ("walk", 88), ("run", 118), ("rest", 83)]:
            self.tag(activity, hr)
            self.intent(random.choice(["Content", "Greeting", "Playful"]), 0.78)
            time.sleep(1)
        self.feed_event("consumption", consumedG=42, eatingVelocityGpm=16)

    def hungry_loop(self) -> None:
        self.tag("walk", 84)
        result = self.intent("Hungry", 0.91)
        command_id = next((item["id"] for item in result.get("fusion", []) if item["type"] == "command"), None)
        if command_id:
            self.feed_event("dispense_ack", commandId=command_id, actualMassG=35, status="dispensed")

    def distress_alert(self) -> None:
        self.tag("rest", 117)
        self.intent("Distress", 0.89)

    def feeder_jam(self) -> None:
        self.feed_event("jam", status="JAM_FAULT", metadata={"encoderStallMs": 720})

    def offline_device(self) -> None:
        print("Offline scenario is represented by stopping heartbeats for >5 minutes.")
        self.tag("rest", None)


def main() -> None:
    parser = argparse.ArgumentParser(description="Emit simulated WigglyWoosh device events.")
    parser.add_argument("scenario", choices=["normal-day", "hungry-loop", "distress-alert", "feeder-jam", "offline-device"])
    parser.add_argument("--api-url", default="http://localhost:8000")
    args = parser.parse_args()

    sim = Simulator(args.api_url)
    scenario = args.scenario.replace("-", "_")
    getattr(sim, scenario)()
    print(f"Completed scenario: {args.scenario}")


if __name__ == "__main__":
    main()
