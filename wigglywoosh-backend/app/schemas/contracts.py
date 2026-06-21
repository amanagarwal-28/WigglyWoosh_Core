from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import ActivityClass, FeedEventType, IntentClass


class HubIntentIn(BaseModel):
    device_id: str = Field(alias="deviceId")
    pet_id: str = Field(alias="petId")
    intent_class: IntentClass = Field(alias="intentClass")
    confidence: float = Field(ge=0, le=1)
    timestamp_utc: datetime = Field(alias="timestampUtc")
    audio_segment_id: str | None = Field(default=None, alias="audioSegmentId")
    snr_score: float = Field(alias="snrScore")
    model_name: str = Field(default="zooglossia-sim-audio", alias="modelName")
    model_version: str = Field(default="0.1.0", alias="modelVersion")
    dataset_source: str = Field(default="DogSpeak_Dataset", alias="datasetSource")
    species: str = "dog"
    breed: str | None = "German Shepherd"

    model_config = ConfigDict(populate_by_name=True)


class AccelVector(BaseModel):
    x: float
    y: float
    z: float


class TagTelemetryIn(BaseModel):
    device_id: str = Field(alias="deviceId")
    pet_id: str = Field(alias="petId")
    activity_class: ActivityClass = Field(alias="activityClass")
    hr_bpm: int | None = Field(default=None, ge=40, le=240, alias="hrBpm")
    spo2_pct: float | None = Field(default=None, ge=0, le=100, alias="spo2Pct")
    accel: AccelVector | None = None
    battery_pct: int = Field(ge=0, le=100, alias="batteryPct")
    timestamp_utc: datetime = Field(alias="timestampUtc")

    model_config = ConfigDict(populate_by_name=True)

    @field_validator("hr_bpm")
    @classmethod
    def allow_null_but_validate_values(cls, value: int | None) -> int | None:
        return value


class FeedEventIn(BaseModel):
    device_id: str = Field(alias="deviceId")
    pet_id: str = Field(alias="petId")
    event_type: FeedEventType = Field(alias="eventType")
    timestamp_utc: datetime = Field(alias="timestampUtc")
    actual_mass_g: float | None = Field(default=None, ge=0, alias="actualMassG")
    consumed_g: float | None = Field(default=None, ge=0, alias="consumedG")
    eating_velocity_gpm: float | None = Field(default=None, ge=0, alias="eatingVelocityGpm")
    command_id: str | None = Field(default=None, alias="commandId")
    status: str | None = None
    metadata: dict[str, Any] | None = None

    model_config = ConfigDict(populate_by_name=True)


class FeedCommandIn(BaseModel):
    pet_id: str = Field(alias="petId")
    feeder_id: str | None = Field(default=None, alias="feederId")
    portion_g: int = Field(ge=5, le=150, alias="portionG")
    trigger: Literal["manual", "ai_hungry"] = "manual"

    model_config = ConfigDict(populate_by_name=True)


class FeedCommandOut(BaseModel):
    id: str
    pet_id: str = Field(alias="petId")
    feeder_id: str = Field(alias="feederId")
    portion_g: int = Field(alias="portionG")
    trigger: str
    status: str
    reason: str | None
    created_at: datetime = Field(alias="createdAt")

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class AckOut(BaseModel):
    status: str
    id: str
    fusion: list[dict[str, Any]] = []


class DashboardOut(BaseModel):
    pet: dict[str, Any]
    devices: list[dict[str, Any]]
    latest_intent: dict[str, Any] | None = Field(alias="latestIntent")
    latest_telemetry: dict[str, Any] | None = Field(alias="latestTelemetry")
    alerts: list[dict[str, Any]]
    feed_history: list[dict[str, Any]] = Field(alias="feedHistory")
    fusion_events: list[dict[str, Any]] = Field(alias="fusionEvents")
    commands: list[dict[str, Any]]
    trends: dict[str, Any]

    model_config = ConfigDict(populate_by_name=True)
