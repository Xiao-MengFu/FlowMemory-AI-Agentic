# backend/services/realtime/session_manager.py
import asyncio
import base64
import uuid
from typing import Dict, Optional, Any, AsyncGenerator
from backend.core.logger import logger
from backend.services.agent_engine import AgentEngine
from backend.services.realtime.asr_tts_service import ASRService, TTSService

class RealtimeSession:
    """单次实时对话会话（支持 ASR → Agent → TTS 全链路异步流）"""
    
    def __init__(self, session_id: str, agent_id: int, asr_config: Dict, tts_config: Dict, enable_trace: bool = False):
        self.session_id = session_id
        self.agent_id = agent_id
        self.asr_config = asr_config
        self.tts_config = tts_config
        self.enable_trace = enable_trace
        self.engine = AgentEngine(agent_id=agent_id, session_id=session_id)
        
        self._audio_buffer = bytearray()
        self._is_processing = False
        self._interrupt_event = asyncio.Event()
        self._history: list = []
        
        self._asr_task: Optional[asyncio.Task] = None
        self._tts_task: Optional[asyncio.Task] = None

    async def process_audio_chunk(self, audio_b64: str, is_final: bool) -> Dict[str, Any]:
        """处理音频块（流式 ASR → Agent → 流式 TTS）"""
        if self._interrupt_event.is_set():
            self._interrupt_event.clear()
            return {"status": "interrupted"}

        if not audio_b64 and not is_final:
            return {"status": "empty"}

        # 1. 解码并缓存音频
        if audio_b64:
            chunk_bytes = base64.b64decode(audio_b64)
            self._audio_buffer.extend(chunk_bytes)

        # 非结束帧：仅缓冲并返回部分识别结果（模拟 VAD 活跃状态）
        if not is_final:
            partial_text = await self._mock_partial_asr(self._audio_buffer[-2048:] if len(self._audio_buffer) > 2048 else self._audio_buffer)
            return {"status": "partial_transcript", "text": partial_text}

        # 2. 触发完整 ASR 识别
        recognized_text = ""
        try:
            async def audio_stream_gen():
                yield bytes(self._audio_buffer)
            
            async for partial in ASRService.transcribe_stream(
                audio_stream_gen(),
                model_name=self.asr_config.get("model", "siliconflow/whisper-large-v3"),
                api_key=self.asr_config.get("api_key"),
                language=self.asr_config.get("language", "zh")
            ):
                recognized_text = partial
        except Exception as e:
            logger.error("ASR failed", error=str(e))
            return {"status": "asr_error", "message": str(e)}

        self._audio_buffer.clear()
        if not recognized_text.strip():
            return {"status": "no_speech"}

        # 3. 调用 Agent 推理
        try:
            if not self.engine._agent:
                await self.engine.build_agent(
                    agent_config={"model_id": self.asr_config.get("fallback_model_id", 1)},
                    sys_prompt="你是一个实时语音助手。请用简短、口语化的方式回答，避免长篇大论。",
                    enable_tracing=self.enable_trace,
                    history=self._history
                )
            
            self._history.append({"role": "user", "content": recognized_text})
            result = await self.engine.run(user_msg=recognized_text)
            reply_text = result.get("response", "抱歉，我没听清。")
            self._history.append({"role": "assistant", "content": reply_text})

            # 4. 启动 TTS 流式合成（返回异步生成器）
            async def tts_stream():
                async for audio_b64 in TTSService.synthesize_stream(
                    text=reply_text,
                    model_name=self.tts_config.get("model", "siliconflow/cosyvoice-300m"),
                    api_key=self.tts_config.get("api_key"),
                    voice=self.tts_config.get("voice", "female_zh")
                ):
                    if self._interrupt_event.is_set():
                        break
                    yield audio_b64

            return {
                "status": "success",
                "text": recognized_text,
                "reply": reply_text,
                "audio_stream": tts_stream(),
                "trace_enabled": self.enable_trace
            }
        except Exception as e:
            logger.error("Agent run failed", error=str(e))
            return {"status": "agent_error", "message": str(e)}

    async def _mock_partial_asr(self, audio_bytes: bytes) -> str:
        """模拟 VAD 活跃时的部分识别文本（实际应接流式 ASR API）"""
        await asyncio.sleep(0.05)
        return "正在聆听..." if len(audio_bytes) < 1024 else "识别中..."

    async def interrupt(self):
        """打断当前生成/播报"""
        self._interrupt_event.set()
        if self._asr_task and not self._asr_task.done():
            self._asr_task.cancel()
        if self._tts_task and not self._tts_task.done():
            self._tts_task.cancel()

    async def close(self):
        """关闭会话，清理资源"""
        await self.interrupt()
        self._audio_buffer.clear()
        self._history.clear()


class RealtimeSessionManager:
    """实时会话管理器（单例）"""
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.sessions: Dict[str, RealtimeSession] = {}
        return cls._instance

    async def create_session(self, agent_id: int, asr_config: Dict, tts_config: Dict, enable_trace: bool = False) -> str:
        session_id = f"rt_{uuid.uuid4().hex[:8]}"
        self.sessions[session_id] = RealtimeSession(session_id, agent_id, asr_config, tts_config, enable_trace)
        logger.info("Realtime session created", session_id=session_id)
        return session_id

    async def get_session(self, session_id: str) -> Optional[RealtimeSession]:
        return self.sessions.get(session_id)

    async def close_session(self, session_id: str):
        session = self.sessions.pop(session_id, None)
        if session:
            await session.close()
            logger.info("Realtime session closed", session_id=session_id)