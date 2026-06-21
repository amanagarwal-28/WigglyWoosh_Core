import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class DeviceType(str, enum.Enum):
    hub = "hub"
    tag = "tag"
    feeder = "feeder"


class DeviceStatus(str, enum.Enum):
    online = "online"
    offline = "offline"
    jam_fault = "jam_fault"
    empty_hopper = "empty_hopper"


class IntentClass(str, enum.Enum):
    Hungry = "Hungry"
    Playful = "Playful"
    Alert = "Alert"
    Anxious = "Anxious"
    Distress = "Distress"
    Pain = "Pain"
    Territorial = "Territorial"
    Greeting = "Greeting"
    Bored = "Bored"
    Content = "Content"
    Requesting = "Requesting"
    Inconclusive = "Inconclusive"


class ActivityClass(str, enum.Enum):
    rest = "rest"
    walk = "walk"
    run = "run"
    shake = "shake"


class FeedEventType(str, enum.Enum):
    heartbeat = "heartbeat"
    dispense_ack = "dispense_ack"
    jam = "jam"
    empty_hopper = "empty_hopper"
    consumption = "consumption"
    status = "status"


class AlertSeverity(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"


class CommandStatus(str, enum.Enum):
    queued = "queued"
    acknowledged = "acknowledged"
    blocked = "blocked"


class Pet(Base):
    __tablename__ = "pets"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    species: Mapped[str] = mapped_column(String(40), nullable=False, default="dog")
    breed: Mapped[str | None] = mapped_column(String(80))
    weight_kg: Mapped[float | None] = mapped_column(Float)
    age_years: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)

    devices: Mapped[list["Device"]] = relationship(back_populates="pet")
    baseline: Mapped["PetBaseline"] = relationship(back_populates="pet", uselist=False)


class Device(Base):
    __tablename__ = "devices"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    pet_id: Mapped[str] = mapped_column(ForeignKey("pets.id"), nullable=False, index=True)
    type: Mapped[DeviceType] = mapped_column(Enum(DeviceType), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[DeviceStatus] = mapped_column(Enum(DeviceStatus), default=DeviceStatus.offline)
    battery_pct: Mapped[int | None] = mapped_column(Integer)
    wifi_rssi: Mapped[int | None] = mapped_column(Integer)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    pet: Mapped[Pet] = relationship(back_populates="devices")


class PetBaseline(Base):
    __tablename__ = "pet_baselines"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    pet_id: Mapped[str] = mapped_column(ForeignKey("pets.id"), unique=True, nullable=False)
    resting_hr_bpm: Mapped[int] = mapped_column(Integer, default=82)
    activity_window_hours: Mapped[int] = mapped_column(Integer, default=4)
    daily_food_limit_g: Mapped[int] = mapped_column(Integer, default=800)

    pet: Mapped[Pet] = relationship(back_populates="baseline")


class HubIntentEvent(Base):
    __tablename__ = "hub_intent_events"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), nullable=False, index=True)
    pet_id: Mapped[str] = mapped_column(ForeignKey("pets.id"), nullable=False, index=True)
    intent_class: Mapped[IntentClass] = mapped_column(Enum(IntentClass), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    timestamp_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    audio_segment_id: Mapped[str | None] = mapped_column(String(120))
    snr_score: Mapped[float] = mapped_column(Float, nullable=False)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False, default="zooglossia-sim-audio")
    model_version: Mapped[str] = mapped_column(String(40), nullable=False, default="0.1.0")
    dataset_source: Mapped[str] = mapped_column(String(160), nullable=False, default="DogSpeak_Dataset")
    species: Mapped[str] = mapped_column(String(40), nullable=False, default="dog")
    breed: Mapped[str | None] = mapped_column(String(80), default="German Shepherd")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class TagTelemetry(Base):
    __tablename__ = "tag_telemetry"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), nullable=False, index=True)
    pet_id: Mapped[str] = mapped_column(ForeignKey("pets.id"), nullable=False, index=True)
    activity_class: Mapped[ActivityClass] = mapped_column(Enum(ActivityClass), nullable=False)
    hr_bpm: Mapped[int | None] = mapped_column(Integer)
    spo2_pct: Mapped[float | None] = mapped_column(Float)
    accel: Mapped[dict | None] = mapped_column(JSON)
    battery_pct: Mapped[int] = mapped_column(Integer, nullable=False)
    timestamp_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class FeedEvent(Base):
    __tablename__ = "feed_events"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), nullable=False, index=True)
    pet_id: Mapped[str] = mapped_column(ForeignKey("pets.id"), nullable=False, index=True)
    event_type: Mapped[FeedEventType] = mapped_column(Enum(FeedEventType), nullable=False)
    timestamp_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    actual_mass_g: Mapped[float | None] = mapped_column(Float)
    consumed_g: Mapped[float | None] = mapped_column(Float)
    eating_velocity_gpm: Mapped[float | None] = mapped_column(Float)
    command_id: Mapped[str | None] = mapped_column(String)
    status: Mapped[str | None] = mapped_column(String(80))
    metadata_json: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class DispenseCommand(Base):
    __tablename__ = "dispense_commands"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    pet_id: Mapped[str] = mapped_column(ForeignKey("pets.id"), nullable=False, index=True)
    feeder_id: Mapped[str] = mapped_column(ForeignKey("devices.id"), nullable=False, index=True)
    portion_g: Mapped[int] = mapped_column(Integer, nullable=False)
    trigger: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[CommandStatus] = mapped_column(Enum(CommandStatus), default=CommandStatus.queued)
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class FusionEvent(Base):
    __tablename__ = "fusion_events"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    pet_id: Mapped[str] = mapped_column(ForeignKey("pets.id"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    provenance: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    pet_id: Mapped[str] = mapped_column(ForeignKey("pets.id"), nullable=False, index=True)
    alert_type: Mapped[str] = mapped_column(String(80), nullable=False)
    severity: Mapped[AlertSeverity] = mapped_column(Enum(AlertSeverity), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    requires_ack: Mapped[bool] = mapped_column(Boolean, default=False)
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, index=True)
