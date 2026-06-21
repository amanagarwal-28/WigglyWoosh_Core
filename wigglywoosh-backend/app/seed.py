from sqlalchemy import select

from app.database import SessionLocal, init_db
from app.models import Device, DeviceStatus, DeviceType, Pet, PetBaseline

DEMO_PET_ID = "pet-demo-momo"
DEMO_HUB_ID = "hub-demo-001"
DEMO_TAG_ID = "tag-demo-001"
DEMO_FEEDER_ID = "feed-demo-001"


def seed_demo() -> None:
    init_db()
    with SessionLocal() as db:
        pet = db.get(Pet, DEMO_PET_ID)
        if not pet:
            pet = Pet(
                id=DEMO_PET_ID,
                name="Momo",
                species="dog",
                breed="German Shepherd",
                weight_kg=18.4,
                age_years=4,
            )
            db.add(pet)

        if not db.scalars(select(PetBaseline).where(PetBaseline.pet_id == DEMO_PET_ID)).first():
            db.add(PetBaseline(pet_id=DEMO_PET_ID, resting_hr_bpm=82))

        devices = [
            (DEMO_HUB_ID, DeviceType.hub, "Living Room Wiggly Hub"),
            (DEMO_TAG_ID, DeviceType.tag, "Momo Smart Tag"),
            (DEMO_FEEDER_ID, DeviceType.feeder, "Kitchen Smart Feeder"),
        ]
        for device_id, device_type, name in devices:
            if not db.get(Device, device_id):
                db.add(
                    Device(
                        id=device_id,
                        pet_id=DEMO_PET_ID,
                        type=device_type,
                        name=name,
                        status=DeviceStatus.online,
                    )
                )
        db.commit()


if __name__ == "__main__":
    seed_demo()
    print("Seeded demo pet and devices.")
