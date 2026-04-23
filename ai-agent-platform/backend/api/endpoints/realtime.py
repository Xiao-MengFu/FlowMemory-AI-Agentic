from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from backend.services.realtime.session_manager import RealtimeSessionManager
from backend.core.logger import logger
import json

router = APIRouter(prefix="/ws", tags=["实时智能体"])
session_manager = RealtimeSessionManager()

@router.websocket("/realtime")
async def realtime_endpoint(websocket: WebSocket):
    await websocket.accept()
    session_id = None
    try:
        while True:
            raw_data = await websocket.receive_text()
            payload = json.loads(raw_data)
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
                if session:
                    response = await session.process_audio_chunk(
                        audio_b64=payload.get("audio_base64", ""),
                        is_final=payload.get("is_final", False)
                    )
                    await websocket.send_json({"cmd": "response", **response})

            elif cmd == "text_fallback" and session_id:
                # 文本兜底（当麦克风不可用时）
                session = await session_manager.get_session(session_id)
                if session:
                    response = await session.process_audio_chunk(
                        audio_b64="", is_final=True
                    )
                    await websocket.send_json({"cmd": "response", "text": payload.get("text", ""), "reply": "文本模式回复占位", **response})

            elif cmd == "interrupt" and session_id:
                session = await session_manager.get_session(session_id)
                if session:
                    await session.interrupt()
                    await websocket.send_json({"cmd": "interrupted"})

            elif cmd == "ping":
                await websocket.send_json({"cmd": "pong"})

    except WebSocketDisconnect:
        logger.info("Realtime WS disconnected", session_id=session_id)
    except json.JSONDecodeError:
        logger.warning("Invalid JSON received on WS")
    except Exception as e:
        logger.error("Realtime WS critical error", error=str(e))
        try:
            await websocket.send_json({"cmd": "error", "message": str(e)})
        except:
            pass
    finally:
        if session_id:
            await session_manager.close_session(session_id)