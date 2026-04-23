# backend/services/realtime/session_manager.py
import asyncio
import base64
import json
import uuid
from typing import Dict, Optional, Any, AsyncGenerator
from backend.core.logger import logger
from backend.services.agent_engine import AgentEngine
from backend.services.realtime.asr_tts_service import ASRService, TTSService

class RealtimeSession:
    """单次实时对话会话（支持 ASR → Agent → TTS 全链路）"""
    
    def __init__(
        self,
        session_id: str,
        agent_id: int,
        asr_config: Dict,
        tts_config: Dict,
        enable_trace: bool = False
    ):
        self.session_id = session_id
        self.agent_id = agent_id
        self.asr_config = asr_config
        self.tts_config = tts_config
        self.enable_trace = enable_trace
        self.engine = AgentEngine(agent_id=agent_id, session_id=session_id)
        
        # 音频缓冲区
        self._audio_buffer = bytearray()
        self._is_processing = False
        self._interrupt_event = asyncio.Event()
        self._history: list = []  # 对话历史上下文
        
        # 流式任务控制
        self._asr_task: Optional[asyncio.Task] = None
        self._tts_task: Optional[asyncio.Task] = None

    async def process_audio_chunk(self, audio_b64: str, is_final: bool) -> Dict[str, Any]:
        """处理音频块（流式 ASR → Agent → 流式 TTS）"""
        if not audio_b64:
            return {"status": "empty"}

        # 1. 解码并缓存音频
        chunk_bytes = base64.b64decode(audio_b64)
        self._audio_buffer.extend(chunk_bytes)

        if not is_final:
            return {"status": "buffering", "buffer_size": len(self._audio_buffer)}

        # 2. 触发 ASR 流式识别
        recognized_text = ""
        async def audio_stream():
            yield self._audio_buffer
        
        try:
            async for partial in ASRService.transcribe_stream(
                audio_stream(),
                model_name=self.asr_config.get("model", "siliconflow/whisper-large-v3"),
                api_key=self.asr_config.get("api_key"),
                language=self.asr_config.get("language", "zh")
            ):
                recognized_text = partial  # 累积最新部分结果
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
                    sys_prompt="你是一个实时语音助手。请用简短、口语化的方式回答。",
                    enable_tracing=self.enable_trace,
                    history=self._history
                )
            
            self._history.append({"role": "user", "content": recognized_text})
            result = await self.engine.run(user_msg=recognized_text)
            reply_text = result.get("response", "抱歉，我没听清。")
            self._history.append({"role": "assistant", "content": reply_text})

            # 4. 启动 TTS 流式合成（返回音频流）
            async def tts_stream():
                async for audio_b64 in TTSService.synthesize_stream(
                    text=reply_text,
                    model_name=self.tts_config.get("model", "siliconflow/cosyvoice-300m"),
                    api_key=self.tts_config.get("api_key"),
                    voice=self.tts_config.get("voice", "female_zh")
                ):
                    yield audio_b64

            return {
                "status": "success",
                "text": recognized_text,
                "reply": reply_text,
                "audio_stream": tts_stream(),  # 返回异步生成器
                "trace_enabled": self.enable_trace
            }
        except Exception as e:
            logger.error("Agent run failed", error=str(e))
            return {"status": "agent_error", "message": str(e)}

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

    async def create_session(
        self,
        agent_id: int,
        asr_config: Dict,
        tts_config: Dict,
        enable_trace: bool = False
    ) -> str:
        session_id = f"rt_{uuid.uuid4().hex[:8]}"
        self.sessions[session_id] = RealtimeSession(
            session_id, agent_id, asr_config, tts_config, enable_trace
        )
        logger.info("Realtime session created", session_id=session_id)
        return session_id

    async def get_session(self, session_id: str) -> Optional[RealtimeSession]:
        return self.sessions.get(session_id)

    async def close_session(self, session_id: str):
        session = self.sessions.pop(session_id, None)
        if session:
            await session.close()
            logger.info("Realtime session closed", session_id=session_id)