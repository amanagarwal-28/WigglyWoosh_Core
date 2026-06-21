from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Alert,
    Device,
    FeedEvent,
    HubIntentEvent,
    Pet,
    PetBaseline,
    TagTelemetry,
    DispenseCommand,
    FusionEvent,
)
from app.schemas import AckOut, FeedCommandIn, FeedCommandOut, FeedEventIn, HubIntentIn, TagTelemetryIn
from app.services.events import broker
from app.services.fusion import (
    create_feed_command,
    evaluate_after_feed_event,
    evaluate_after_intent,
    evaluate_after_telemetry,
    touch_device,
)

router = APIRouter()


def _dict_event(obj: Any) -> dict[str, Any]:
    payload = {}
    for column in obj.__table__.columns:
        value = getattr(obj, column.name)
        payload[column.name] = value.value if hasattr(value, "value") else value
    return payload


@router.post("/api/ingest/hub-intents", response_model=AckOut)
async def ingest_hub_intent(payload: HubIntentIn, db: Session = Depends(get_db)) -> AckOut:
    if payload.audio_segment_id and payload.audio_segment_id.lower().endswith((".wav", ".mp3", ".pcm")):
        raise HTTPException(status_code=422, detail="Raw audio uploads are not accepted by this endpoint.")
    touch_device(db, payload.device_id)
    event = HubIntentEvent(
        device_id=payload.device_id,
        pet_id=payload.pet_id,
        intent_class=payload.intent_class,
        confidence=payload.confidence,
        timestamp_utc=payload.timestamp_utc,
        audio_segment_id=payload.audio_segment_id,
        snr_score=payload.snr_score,
        model_name=payload.model_name,
        model_version=payload.model_version,
        dataset_source=payload.dataset_source,
        species=payload.species,
        breed=payload.breed,
    )
    db.add(event)
    db.flush()
    fusion = evaluate_after_intent(db, event)
    db.commit()
    await broker.publish("hub_intent", {"id": event.id, "petId": event.pet_id, "fusion": fusion})
    return AckOut(status="accepted", id=event.id, fusion=fusion)


@router.post("/api/ingest/tag-telemetry", response_model=AckOut)
async def ingest_tag_telemetry(payload: TagTelemetryIn, db: Session = Depends(get_db)) -> AckOut:
    touch_device(db, payload.device_id)
    event = TagTelemetry(
        device_id=payload.device_id,
        pet_id=payload.pet_id,
        activity_class=payload.activity_class,
        hr_bpm=payload.hr_bpm,
        spo2_pct=payload.spo2_pct,
        accel=payload.accel.model_dump() if payload.accel else None,
        battery_pct=payload.battery_pct,
        timestamp_utc=payload.timestamp_utc,
    )
    device = db.get(Device, payload.device_id)
    if device:
        device.battery_pct = payload.battery_pct
    db.add(event)
    db.flush()
    fusion = evaluate_after_telemetry(db, event)
    db.commit()
    await broker.publish("tag_telemetry", {"id": event.id, "petId": event.pet_id, "fusion": fusion})
    return AckOut(status="accepted", id=event.id, fusion=fusion)


@router.post("/api/ingest/feed-events", response_model=AckOut)
async def ingest_feed_event(payload: FeedEventIn, db: Session = Depends(get_db)) -> AckOut:
    touch_device(db, payload.device_id)
    event = FeedEvent(
        device_id=payload.device_id,
        pet_id=payload.pet_id,
        event_type=payload.event_type,
        timestamp_utc=payload.timestamp_utc,
        actual_mass_g=payload.actual_mass_g,
        consumed_g=payload.consumed_g,
        eating_velocity_gpm=payload.eating_velocity_gpm,
        command_id=payload.command_id,
        status=payload.status,
        metadata_json=payload.metadata,
    )
    db.add(event)
    db.flush()
    fusion = evaluate_after_feed_event(db, event)
    db.commit()
    await broker.publish("feed_event", {"id": event.id, "petId": event.pet_id, "fusion": fusion})
    return AckOut(status="accepted", id=event.id, fusion=fusion)


@router.post("/api/feed/commands", response_model=FeedCommandOut)
async def create_command(payload: FeedCommandIn, db: Session = Depends(get_db)) -> DispenseCommand:
    command = create_feed_command(
        db,
        pet_id=payload.pet_id,
        feeder_id=payload.feeder_id,
        portion_g=payload.portion_g,
        trigger=payload.trigger,
    )
    db.commit()
    await broker.publish("feed_command", {"id": command.id, "petId": command.pet_id, "status": command.status})
    return command


@router.get("/api/pets/{pet_id}/dashboard")
def pet_dashboard(pet_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    pet = db.get(Pet, pet_id)
    if not pet:
        raise HTTPException(status_code=404, detail="Pet not found")

    devices = db.scalars(select(Device).where(Device.pet_id == pet_id)).all()
    intent = db.scalars(
        select(HubIntentEvent).where(HubIntentEvent.pet_id == pet_id).order_by(desc(HubIntentEvent.timestamp_utc)).limit(1)
    ).first()
    telemetry = db.scalars(
        select(TagTelemetry).where(TagTelemetry.pet_id == pet_id).order_by(desc(TagTelemetry.timestamp_utc)).limit(1)
    ).first()
    alerts = db.scalars(select(Alert).where(Alert.pet_id == pet_id).order_by(desc(Alert.created_at)).limit(10)).all()
    feed_history = db.scalars(
        select(FeedEvent).where(FeedEvent.pet_id == pet_id).order_by(desc(FeedEvent.timestamp_utc)).limit(20)
    ).all()
    commands = db.scalars(
        select(DispenseCommand).where(DispenseCommand.pet_id == pet_id).order_by(desc(DispenseCommand.created_at)).limit(10)
    ).all()
    fusion_events = db.scalars(
        select(FusionEvent).where(FusionEvent.pet_id == pet_id).order_by(desc(FusionEvent.created_at)).limit(10)
    ).all()
    trend_rows = db.scalars(
        select(TagTelemetry).where(TagTelemetry.pet_id == pet_id).order_by(desc(TagTelemetry.timestamp_utc)).limit(24)
    ).all()
    baseline = db.scalars(select(PetBaseline).where(PetBaseline.pet_id == pet_id)).first()

    return {
        "pet": _dict_event(pet) | {"baselineHrBpm": baseline.resting_hr_bpm if baseline else None},
        "devices": [_dict_event(device) | {"isStale": _is_stale(device.last_seen_at)} for device in devices],
        "latestIntent": _dict_event(intent) if intent else None,
        "latestTelemetry": _dict_event(telemetry) if telemetry else None,
        "alerts": [_dict_event(alert) for alert in alerts],
        "feedHistory": [_dict_event(item) for item in feed_history],
        "fusionEvents": [_dict_event(item) for item in fusion_events],
        "commands": [_dict_event(item) for item in commands],
        "trends": {
            "hr": [
                {"timestampUtc": row.timestamp_utc, "value": row.hr_bpm}
                for row in reversed(trend_rows)
                if row.hr_bpm is not None
            ],
            "activity": [
                {"timestampUtc": row.timestamp_utc, "value": row.activity_class.value}
                for row in reversed(trend_rows)
            ],
        },
    }


@router.get("/api/events/stream")
async def event_stream() -> StreamingResponse:
    return StreamingResponse(broker.stream(), media_type="text/event-stream")


def _is_stale(last_seen_at: datetime | None) -> bool:
    if last_seen_at is None:
        return True
    if last_seen_at.tzinfo is None:
        last_seen_at = last_seen_at.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - last_seen_at).total_seconds() > 300
