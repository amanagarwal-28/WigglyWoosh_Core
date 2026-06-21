from __future__ import annotations

import hashlib

INTENTS = [
    "Hungry",
    "Playful",
    "Alert",
    "Anxious",
    "Distress",
    "Pain",
    "Territorial",
    "Greeting",
    "Bored",
    "Content",
    "Requesting",
]


def classify(sample_id: str) -> dict[str, float | str]:
    """Return a deterministic fake Zooglossia result for simulator/demo use."""
    digest = hashlib.sha256(sample_id.encode("utf-8")).hexdigest()
    index = int(digest[:2], 16) % len(INTENTS)
    confidence = 0.62 + (int(digest[2:4], 16) / 255) * 0.34
    return {
        "intentClass": INTENTS[index],
        "confidence": round(confidence, 2),
        "modelName": "zooglossia-sim-audio",
        "modelVersion": "0.1.0",
        "datasetSource": "DogSpeak_Dataset",
        "species": "dog",
        "breed": "German Shepherd",
    }
