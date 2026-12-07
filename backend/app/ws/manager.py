import asyncio
import json
import logging
from collections import defaultdict
from typing import Any

from fastapi import WebSocket

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class ChatConnectionManager:
    """自建 WebSocket 连接管理器：单机内存路由，配置 REDIS_URL 后自动启用 Redis Pub/Sub 跨进程广播。"""

    def __init__(self) -> None:
        self._connections: dict[int, set[WebSocket]] = defaultdict(set)
        self._redis = None
        self._pubsub = None
        self._listener_task: asyncio.Task | None = None
        self._channel = "xijiaxi:ws:broadcast"

    async def start(self) -> None:
        settings = get_settings()
        if not settings.REDIS_URL:
            return
        try:
            import redis.asyncio as aioredis

            self._redis = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
            await self._redis.ping()
            self._pubsub = self._redis.pubsub()
            await self._pubsub.subscribe(self._channel)
            self._listener_task = asyncio.create_task(self._redis_listener())
            logger.info("WebSocket Redis Pub/Sub bridge enabled.")
        except Exception as exc:
            logger.warning("Redis unavailable (%s); falling back to in-memory WebSocket delivery.", exc)
            self._redis = None
            self._pubsub = None

    async def stop(self) -> None:
        if self._listener_task:
            self._listener_task.cancel()
            self._listener_task = None
        if self._pubsub:
            await self._pubsub.unsubscribe(self._channel)
            await self._pubsub.close()
            self._pubsub = None
        if self._redis:
            await self._redis.close()
            self._redis = None

    async def _redis_listener(self) -> None:
        assert self._pubsub is not None
        try:
            async for message in self._pubsub.listen():
                if message.get("type") != "message":
                    continue
                envelope = json.loads(message["data"])
                user_id = int(envelope["user_id"])
                payload = envelope["payload"]
                await self._deliver_local(user_id, payload)
        except asyncio.CancelledError:
            pass
        except Exception as exc:
            logger.error("Redis listener error: %s", exc)

    async def connect(self, user_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections[user_id].add(websocket)

    def disconnect(self, user_id: int, websocket: WebSocket) -> None:
        conns = self._connections.get(user_id)
        if not conns:
            return
        conns.discard(websocket)
        if not conns:
            self._connections.pop(user_id, None)

    async def _deliver_local(self, user_id: int, payload: dict[str, Any]) -> None:
        conns = list(self._connections.get(user_id, ()))
        dead: list[WebSocket] = []
        for ws in conns:
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(user_id, ws)

    async def send_to_user(self, user_id: int, payload: dict[str, Any]) -> None:
        if self._redis is not None:
            try:
                await self._redis.publish(
                    self._channel,
                    json.dumps({"user_id": user_id, "payload": payload}, ensure_ascii=False),
                )
                return
            except Exception as exc:
                logger.warning("Redis publish failed (%s); falling back to local send.", exc)
        await self._deliver_local(user_id, payload)

    def online_count(self) -> int:
        return len(self._connections)

    def is_online(self, user_id: int) -> bool:
        return bool(self._connections.get(user_id))


ws_manager = ChatConnectionManager()
