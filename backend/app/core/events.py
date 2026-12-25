"""Real-time WebSocket connection manager and event bus."""
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set
from fastapi import WebSocket


class ConnectionManager:
    """Manages authenticated WebSocket connections scoped by tenant_id and branch_id."""

    def __init__(self) -> None:
        # key: "{tenant_id}:{branch_id}" or "{tenant_id}:*"
        self._connections: Dict[str, Set[WebSocket]] = {}

    def _channel_key(self, tenant_id: str, branch_id: Optional[str] = None) -> str:
        return f"{tenant_id}:{branch_id or '*'}"

    async def connect(self, websocket: WebSocket, tenant_id: str, branch_id: Optional[str] = None) -> None:
        await websocket.accept()
        key = self._channel_key(tenant_id, branch_id)
        self._connections.setdefault(key, set()).add(websocket)

    def disconnect(self, websocket: WebSocket, tenant_id: str, branch_id: Optional[str] = None) -> None:
        key = self._channel_key(tenant_id, branch_id)
        if key in self._connections:
            self._connections[key].discard(websocket)
            if not self._connections[key]:
                del self._connections[key]

    async def broadcast_event(
        self,
        *,
        tenant_id: str,
        branch_id: Optional[str],
        entity_id: str,
        event_type: str,
        payload: Dict[str, Any],
    ) -> Dict[str, Any]:
        event_msg = {
            "event_id": str(uuid.uuid4()),
            "tenant_id": str(tenant_id),
            "branch_id": str(branch_id) if branch_id else None,
            "entity_id": str(entity_id),
            "event_type": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }
        targets: List[WebSocket] = []
        if branch_id:
            targets.extend(self._connections.get(self._channel_key(str(tenant_id), str(branch_id)), set()))
        targets.extend(self._connections.get(self._channel_key(str(tenant_id), None), set()))

        dead: List[tuple[str, WebSocket]] = []
        for ws in targets:
            try:
                await ws.send_json(event_msg)
            except Exception:
                dead.append((self._channel_key(str(tenant_id), str(branch_id) if branch_id else None), ws))
        for key, ws in dead:
            if key in self._connections:
                self._connections[key].discard(ws)
        return event_msg


ws_manager = ConnectionManager()

