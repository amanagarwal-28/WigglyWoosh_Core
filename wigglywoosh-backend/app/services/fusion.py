from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models import (
    ActivityClass,
    Alert,
    AlertSeverity,
    CommandStatus,
    Device,
    DeviceStatus,
    DeviceType,
    DispenseCommand,
    FeedEvent,
    FeedEventType,
    FusionEvent,
    HubIntentEvent,
    IntentClass,
    PetBaseline,
    TagTelemetry,
)


def touch_device(db: Session, device_id: str, status: DeviceStatus = DeviceStatus.online) -> None:
    device = db.get(Device, device_id)
    if device:
        device.last_seen_at = datetime.now(timezone.utc)
        device.status = status


def get_feeder(db: Session, pet_id: str) -> Device | None:
    return db.scalars(
        select(Device).where(Device.pet_id == pet_id, Device.type == DeviceType.feeder).limit(1)
    ).first()


def is_feeder_blocked(feeder: Device | None) -> str | None:
    if not feeder:
        return "No feeder is bound to this pet."
    if feeder.status == DeviceStatus.jam_fault:
        return "Feeder has an active jam fault."
    if feeder.status == DeviceStatus.empty_hopper:
        return "Feeder hopper is empty."
    return None


def create_feed_command(
    db: Session,
    *,
    pet_id: str,
    portion_g: int,
    trigger: str,
    feeder_id: str | None = None,
) -> DispenseCommand:
    feeder = db.get(Device, feeder_id) if feeder_id else get_feeder(db, pet_id)
    blocked_reason = is_feeder_blocked(feeder)
    command = DispenseCommand(
        pet_id=pet_id,
        feeder_id=feeder.id if feeder else "unbound-feeder",
        portion_g=portion_g,
        trigger=trigger,
        status=CommandStatus.blocked if blocked_reason else CommandStatus.queued,
        reason=blocked_reason,
    )
    db.add(command)
    db.flush()
    return command


def _latest_tag(db: Session, pet_id: str, around: datetime | None = None) -> TagTelemetry | None:
    stmt = select(TagTelemetry).where(TagTelemetry.pet_id == pet_id)
    if around:
        stmt = stmt.where(
            TagTelemetry.timestamp_utc >= around - timedelta(seconds=30),
            TagTelemetry.timestamp_utc <= around + timedelta(seconds=30),
        )
    return db.scalars(stmt.order_by(desc(TagTelemetry.timestamp_utc)).limit(1)).first()


def _latest_intent(db: Session, pet_id: str, around: datetime | None = None) -> HubIntentEvent | None:
    stmt = select(HubIntentEvent).where(HubIntentEvent.pet_id == pet_id)
    if around:
        stmt = stmt.where(
            HubIntentEvent.timestamp_utc >= around - timedelta(seconds=30),
            HubIntentEvent.timestamp_utc <= around + timedelta(seconds=30),
        )
    return db.scalars(stmt.order_by(desc(HubIntentEvent.timestamp_utc)).limit(1)).first()


def _baseline(db: Session, pet_id: str) -> PetBaseline:
    baseline = db.scalars(select(PetBaseline).where(PetBaseline.pet_id == pet_id)).first()
    if baseline:
        return baseline
    baseline = PetBaseline(pet_id=pet_id)
    db.add(baseline)
    db.flush()
    return baseline


def _record_fusion(
    db: Session, *, pet_id: str, event_type: str, summary: str, provenance: dict[str, Any]
) -> FusionEvent:
    event = FusionEvent(
        pet_id=pet_id,
        event_type=event_type,
        summary=summary,
        provenance=provenance,
    )
    db.add(event)
    db.flush()
    return event


def _record_alert(
    db: Session,
    *,
    pet_id: str,
    alert_type: str,
    severity: AlertSeverity,
    message: str,
    requires_ack: bool = False,
) -> Alert:
    alert = Alert(
        pet_id=pet_id,
        alert_type=alert_type,
        severity=severity,
        message=message,
        requires_ack=requires_ack,
    )
    db.add(alert)
    db.flush()
    return alert


def evaluate_after_intent(db: Session, intent: HubIntentEvent) -> list[dict[str, Any]]:
    outputs: list[dict[str, Any]] = []
    latest_tag = _latest_tag(db, intent.pet_id, intent.timestamp_utc)
    baseline = _baseline(db, intent.pet_id)

    if (
        intent.intent_class == IntentClass.Hungry
        and latest_tag
        and latest_tag.activity_class in {ActivityClass.rest, ActivityClass.walk}
    ):
        command = create_feed_command(
            db, pet_id=intent.pet_id, portion_g=35, trigger="ai_hungry"
        )
        fusion = _record_fusion(
            db,
            pet_id=intent.pet_id,
            event_type="hungry_feed_command",
            summary="Hungry vocalization matched calm recent activity; feeder command queued.",
            provenance={"intentId": intent.id, "telemetryId": latest_tag.id, "commandId": command.id},
        )
        outputs.append({"type": "command", "id": command.id, "fusionEventId": fusion.id})

    if (
        intent.intent_class in {IntentClass.Distress, IntentClass.Pain}
        and latest_tag
        and latest_tag.hr_bpm is not None
        and latest_tag.hr_bpm > baseline.resting_hr_bpm + 20
    ):
        alert = _record_alert(
            db,
            pet_id=intent.pet_id,
            alert_type="elevated_hr_distress",
            severity=AlertSeverity.high,
            message=(
                f"{intent.intent_class.value} vocalization correlated with HR "
                f"{latest_tag.hr_bpm} BPM, above baseline {baseline.resting_hr_bpm} BPM."
            ),
            requires_ack=True,
        )
        fusion = _record_fusion(
            db,
            pet_id=intent.pet_id,
            event_type="health_alert",
            summary="Distress or pain vocalization correlated with elevated heart rate.",
            provenance={"intentId": intent.id, "telemetryId": latest_tag.id, "alertId": alert.id},
        )
        outputs.append({"type": "alert", "id": alert.id, "fusionEventId": fusion.id})

    return outputs


def evaluate_after_telemetry(db: Session, telemetry: TagTelemetry) -> list[dict[str, Any]]:
    latest_intent = _latest_intent(db, telemetry.pet_id, telemetry.timestamp_utc)
    if not latest_intent:
        return []
    return evaluate_after_intent(db, latest_intent)


def evaluate_after_feed_event(db: Session, event: FeedEvent) -> list[dict[str, Any]]:
    outputs: list[dict[str, Any]] = []
    device = db.get(Device, event.device_id)
    if event.event_type == FeedEventType.jam and device:
        device.status = DeviceStatus.jam_fault
        alert = _record_alert(
            db,
            pet_id=event.pet_id,
            alert_type="feeder_jam",
            severity=AlertSeverity.medium,
            message="Feeder jam detected. Dispense commands are blocked until the unit is cleared.",
            requires_ack=True,
        )
        outputs.append({"type": "alert", "id": alert.id})
    elif event.event_type == FeedEventType.empty_hopper and device:
        device.status = DeviceStatus.empty_hopper
        alert = _record_alert(
            db,
            pet_id=event.pet_id,
            alert_type="empty_hopper",
            severity=AlertSeverity.medium,
            message="Feeder hopper appears empty. Refill acknowledgement is required.",
            requires_ack=True,
        )
        outputs.append({"type": "alert", "id": alert.id})
    elif event.event_type == FeedEventType.heartbeat and device:
        device.status = DeviceStatus.online
    elif event.event_type == FeedEventType.dispense_ack and event.command_id:
        command = db.get(DispenseCommand, event.command_id)
        if command:
            command.status = CommandStatus.acknowledged
    return outputs
