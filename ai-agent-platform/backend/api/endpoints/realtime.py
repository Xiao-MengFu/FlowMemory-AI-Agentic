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
            raw_data = await websocket.receive_text()
            payload = json.loads(raw_data)
            cmd = payload.get("cmd")

            if cmd == "init":
                session_id = await session_manager.create_session(
                    agent_id=payload.get("agent_id", 1),
                    enable_trace=payload.get("enable_trace", False)
                )
                await websocket.send_json({"cmd": "ready", "session_id": session_id})

            elif cmd == "audio_chunk" and session_id:
                session = await session_manager.get_session(session_id)
                if not session:
                    await websocket.send_json({"cmd": "error", "message": "Session expired"})
                    continue

                response = await session.process_audio_chunk(
                    audio_b64=payload.get("audio_base64", ""),
                    is_final=payload.get("is_final", False)
                )

                if response["status"] == "success":
                    # 发送文本回复
                    await websocket.send_json({
                        "cmd": "response",
                        "text": response["text"],
                        "reply": response["reply"]
                    })
                    # 流式推送音频
                    async for chunk_b64 in response["audio_stream"]:
                        await websocket.send_json({
                            "cmd": "audio_chunk",
                            "audio_base64": chunk_b64,
                            "is_final": False
                        })
                    await websocket.send_json({"cmd": "audio_chunk", "audio_base64": "", "is_final": True})

                elif response["status"] in ("error", "interrupted"):
                    await websocket.send_json({"cmd": response["status"], "message": response.get("message", "")})

            elif cmd == "interrupt" and session_id:
                session = await session_manager.get_session(session_id)
                if session: await session.interrupt()
                await websocket.send_json({"cmd": "interrupted"})

    except WebSocketDisconnect:
        logger.info("Realtime WS disconnected")
    except json.JSONDecodeError:
        logger.warning("Invalid JSON on WS")
    except Exception as e:
        logger.error("Realtime WS critical error", error=str(e))
        try: await websocket.send_json({"cmd": "error", "message": str(e)})
        except: pass
    finally:
        if session_id: await session_manager.close_session(session_id)