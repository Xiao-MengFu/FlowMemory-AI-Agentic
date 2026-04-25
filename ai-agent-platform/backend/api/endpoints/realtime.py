# backend/api/endpoints/realtime.py
import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from backend.services.realtime.session_manager import RealtimeSessionManager
from backend.core.logger import logger

router = APIRouter(prefix="/ws", tags=["实时智能体"])
session_manager = RealtimeSessionManager()

@router.websocket("/realtime")
async def realtime_endpoint(websocket: WebSocket):
    await websocket.accept()
    session_id = None
    try:
        while True:
            raw = await websocket.receive_text()
            payload = json.loads(raw)
            cmd = payload.get("cmd")
            if cmd == "init":
                session_id = await session_manager.create_session(
                    agent_id=payload.get("agent_id", 1),
                    asr_config=payload.get("asr_config", {}),
                    tts_config=payload.get("tts_config", {}),
                    enable_trace=payload.get("enable_trace", False)
                )
                await websocket.send_json({"cmd": "ready", "session_id": session_id})
            elif cmd == "audio_chunk" and session_id:
                session = await session_manager.get_session(session_id)
                if not session:
                    await websocket.send_json({"cmd": "error", "message": "Session expired"})
                    continue
                response = await session.process_audio_chunk(
                    payload.get("audio_base64", ""),
                    payload.get("is_final", False)
                )
                if response["status"] == "success":
                    await websocket.send_json({
                        "cmd": "response",
                        "text": response.get("text", ""),
                        "reply": response.get("reply", "")
                    })
                elif response["status"] == "error":
                    await websocket.send_json({"cmd": "error", "message": response.get("message", "")})
            elif cmd == "interrupt" and session_id:
                session = await session_manager.get_session(session_id)
                if session:
                    await session.interrupt()
                await websocket.send_json({"cmd": "interrupted"})
    except WebSocketDisconnect:
        logger.info("Realtime WS disconnected")
    except Exception as e:
        logger.error("Realtime WS error", error=str(e))
    finally:
        if session_id:
            await session_manager.close_session(session_id)