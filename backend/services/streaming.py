"""Shared WebSocket loop: forward queued events, send heartbeats, and stop as soon as the browser leaves."""
import asyncio
from fastapi import WebSocket


async def pump_events(websocket: WebSocket, queue: asyncio.Queue, heartbeat_seconds: float = 25) -> None:
    """Send every event from `queue` to the browser until the browser disconnects.

    Listening for the browser's own messages is what lets the server notice a closed tab immediately
    instead of discovering it only when the next event or heartbeat fails to send.
    """
    listener = asyncio.create_task(websocket.receive())
    try:
        while True:
            getter = asyncio.create_task(queue.get())
            done, _pending = await asyncio.wait({getter, listener}, timeout=heartbeat_seconds,
                                                return_when=asyncio.FIRST_COMPLETED)
            if getter in done:
                await websocket.send_json(getter.result().model_dump(mode="json"))
            else:
                getter.cancel()
            if listener in done:
                message = listener.result()
                if message.get("type") == "websocket.disconnect":
                    return
                # Anything the browser sends is ignored; keep listening for the disconnect.
                listener = asyncio.create_task(websocket.receive())
            elif not done:
                await websocket.send_json({"type": "ping"})
    finally:
        listener.cancel()
