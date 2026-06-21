import asyncio
import json
from collections.abc import AsyncGenerator
from datetime import datetime
from typing import Any


class EventBroker:
    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[str]] = set()

    async def publish(self, event: str, payload: dict[str, Any]) -> None:
        message = {
            "event": event,
            "payload": payload,
            "emittedAt": datetime.utcnow().isoformat() + "Z",
        }
        encoded = f"event: {event}\ndata: {json.dumps(message, default=str)}\n\n"
        for queue in list(self._subscribers):
            await queue.put(encoded)

    async def stream(self) -> AsyncGenerator[str, None]:
        queue: asyncio.Queue[str] = asyncio.Queue()
        self._subscribers.add(queue)
        try:
            yield "event: ready\ndata: {\"status\":\"connected\"}\n\n"
            while True:
                try:
                    yield await asyncio.wait_for(queue.get(), timeout=15)
                except asyncio.TimeoutError:
                    yield "event: heartbeat\ndata: {\"status\":\"ok\"}\n\n"
        finally:
            self._subscribers.discard(queue)


broker = EventBroker()
