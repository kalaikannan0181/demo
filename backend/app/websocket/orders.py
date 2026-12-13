from __future__ import annotations

import asyncio
from collections import defaultdict
import json
import logging
from typing import Any
from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
import jwt

from app.api.dependencies import STAFF_ROLES
from app.core.config import settings
from app.core.redis_client import get_redis_client, reset_redis_client
from app.core.security import decode_access_token

logger = logging.getLogger(__name__)
router = APIRouter()

_WS_CHANNEL = "vael:ws:orders"


class OrderWebSocketManager:
    """Stateless-friendly WebSocket fanout using Redis Pub/Sub across horizontal workers."""

    def __init__(self) -> None:
        self.user_connections: dict[str, list[WebSocket]] = defaultdict(list)
        self.admin_connections: list[WebSocket] = []
        self._subscriber_task: asyncio.Task | None = None

    async def connect(self, websocket: WebSocket, user_id: str, is_admin: bool) -> None:
        await websocket.accept()
        self.user_connections[user_id].append(websocket)
        if is_admin:
            self.admin_connections.append(websocket)

    def disconnect(self, websocket: WebSocket, user_id: str) -> None:
        if websocket in self.user_connections[user_id]:
            self.user_connections[user_id].remove(websocket)
        if websocket in self.admin_connections:
            self.admin_connections.remove(websocket)

    async def _deliver_local(self, user_id: str, payload: dict[str, Any]) -> None:
        targets = list(self.user_connections.get(user_id, [])) + list(self.admin_connections)
        seen: set[int] = set()
        for ws in targets:
            if id(ws) in seen:
                continue
            seen.add(id(ws))
            try:
                await ws.send_json(payload)
            except Exception:
                pass

    async def notify_order_update(self, user_id: UUID, payload: dict[str, Any]) -> None:
        uid = str(user_id)
        if settings.REDIS_URL and self._subscriber_task is not None and not self._subscriber_task.done():
            redis_client = get_redis_client()
            if redis_client is not None:
                try:
                    redis_client.publish(_WS_CHANNEL, json.dumps({"user_id": uid, "payload": payload}))
                    return
                except Exception as exc:
                    logger.warning("Redis WS publish failed (%s); delivering locally", exc)
                    reset_redis_client()
        await self._deliver_local(uid, payload)

    async def _pubsub_loop(self) -> None:
        import redis.asyncio as aioredis

        while settings.REDIS_URL:
            pubsub = None
            client = None
            try:
                client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
                pubsub = client.pubsub()
                await pubsub.subscribe(_WS_CHANNEL)
                async for message in pubsub.listen():
                    if message.get("type") != "message":
                        continue
                    data = json.loads(message["data"])
                    await self._deliver_local(data["user_id"], data["payload"])
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning("Redis WS subscriber reconnecting after error: %s", exc)
                await asyncio.sleep(2.0)
            finally:
                if pubsub is not None:
                    try:
                        await pubsub.close()
                    except Exception:
                        pass
                if client is not None:
                    try:
                        await client.aclose()
                    except Exception:
                        pass

    def start_subscriber(self) -> None:
        if settings.REDIS_URL and (self._subscriber_task is None or self._subscriber_task.done()):
            self._subscriber_task = asyncio.create_task(self._pubsub_loop())

    async def stop_subscriber(self) -> None:
        if self._subscriber_task is not None and not self._subscriber_task.done():
            self._subscriber_task.cancel()
            try:
                await self._subscriber_task
            except asyncio.CancelledError:
                pass
            self._subscriber_task = None


ws_manager = OrderWebSocketManager()


@router.websocket("/ws/orders")
async def orders_websocket(websocket: WebSocket) -> None:
    token = websocket.cookies.get("vael_access")
    if not token:
        await websocket.close(code=4401)
        return
    try:
        payload = decode_access_token(token)
        user_id = str(UUID(payload["sub"]))
        is_admin = bool(set(payload.get("roles") or []) & STAFF_ROLES)
    except (jwt.InvalidTokenError, KeyError, ValueError):
        await websocket.close(code=4401)
        return

    await ws_manager.connect(websocket, user_id, is_admin)
    try:
        await websocket.send_json({"type": "connected", "user_id": user_id})
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, user_id)
