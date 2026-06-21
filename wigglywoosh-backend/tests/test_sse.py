import asyncio

from app.services.events import broker


def test_sse_stream_opens() -> None:
    async def read_first_frame() -> str:
        stream = broker.stream()
        try:
            return await stream.__anext__()
        finally:
            await stream.aclose()

    assert "connected" in asyncio.run(read_first_frame())
