from __future__ import annotations

from collections import defaultdict
from typing import Any
from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
import jwt

from app.api.dependencies import STAFF_ROLES
from app.core.security import decode_access_token

router = APIRouter()


class OrderWebSocketManager:
    def __init__(self) -> None:
        self.user_connections: dict[str, list[WebSocket]] = defaultdict(list)
        self.admin_connections: list[WebSocket] = []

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

    async def notify_order_update(self, user_id: UUID, payload: dict[str, Any]) -> None:
        targets = list(self.user_connections.get(str(user_id), [])) + list(self.admin_connections)
        seen: set[int] = set()
        for ws in targets:
            if id(ws) in seen:
                continue
            seen.add(id(ws))
            try:
                await ws.send_json(payload)
            except Exception:
                pass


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
