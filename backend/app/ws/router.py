from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect

from app.core.database import SessionLocal
from app.core.security import decode_access_token
from app.models.user import User
from app.services.chat import mark_conversation_read, send_chat_message
from app.ws.manager import ws_manager

router = APIRouter(tags=["WebSocket 实时文字聊天 (A-11)"])


@router.websocket("/ws/chat")
async def chat_websocket(websocket: WebSocket, token: str = Query(default="")):
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        await websocket.close(code=4001, reason="Unauthorized")
        return

    user_id = int(payload["sub"])
    db_check = SessionLocal()
    try:
        user = db_check.get(User, user_id)
        if not user or user.status != "active":
            await websocket.close(code=4003, reason="User inactive")
            return
    finally:
        db_check.close()

    await ws_manager.connect(user_id, websocket)
    await websocket.send_json({"type": "connected", "data": {"user_id": user_id}})

    try:
        while True:
            incoming = await websocket.receive_json()
            event_type = incoming.get("type")

            if event_type == "ping":
                await websocket.send_json({"type": "pong"})
                continue

            if event_type == "send_message":
                conv_id = int(incoming.get("conversation_id", 0))
                msg_type = incoming.get("msg_type", "text")
                content = str(incoming.get("content", ""))
                client_msg_id = incoming.get("client_msg_id")

                db = SessionLocal()
                try:
                    await send_chat_message(
                        db=db,
                        conversation_id=conv_id,
                        sender_id=user_id,
                        msg_type=msg_type,
                        content=content,
                        client_msg_id=client_msg_id,
                    )
                except HTTPException as exc:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "data": {"code": exc.status_code, "detail": exc.detail, "client_msg_id": client_msg_id},
                        }
                    )
                finally:
                    db.close()
                continue

            if event_type == "mark_read":
                conv_id = int(incoming.get("conversation_id", 0))
                db = SessionLocal()
                try:
                    await mark_conversation_read(db=db, conversation_id=conv_id, reader_id=user_id)
                except HTTPException as exc:
                    await websocket.send_json({"type": "error", "data": {"code": exc.status_code, "detail": exc.detail}})
                finally:
                    db.close()
                continue

            await websocket.send_json({"type": "error", "data": {"detail": f"未知事件类型：{event_type}"}})
    except WebSocketDisconnect:
        ws_manager.disconnect(user_id, websocket)
    except Exception:
        ws_manager.disconnect(user_id, websocket)
