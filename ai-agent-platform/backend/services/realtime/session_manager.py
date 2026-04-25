# backend/services/realtime/session_manager.py
"""
使用 AgentScope 原生 Realtime 模型（OpenAIRealtimeModel）
"""
import asyncio
import base64
import uuid
from typing import Dict, Optional, Any

from backend.core.logger import logger
from backend.core.config_cache import ConfigCache

# 尝试导入 AgentScope 实时模型，如果失败则使用模拟实现
try:
    from agentscope.realtime import OpenAIRealtimeModel
    REALTIME_AVAILABLE = True
except ImportError:
    REALTIME_AVAILABLE = False
    logger.warning("AgentScope realtime module not available, using echo fallback")


class RealtimeSession:
    """基于 AgentScope 原生 Realtime 模型的会话"""

    def __init__(self, session_id: str, agent_id: int, asr_config: Dict, tts_config: Dict, enable_trace: bool = False):
        self.session_id = session_id
        self.agent_id = agent_id
        self.enable_trace = enable_trace
        self._realtime_model: Optional[Any] = None
        self._current_response = ""
        self._interrupted = False

    async def initialize(self):
        """初始化 AgentScope 实时模型"""
        if not REALTIME_AVAILABLE:
            logger.info("Real-time model not available, using echo fallback")
            return

        # 从配置中心获取实时模型配置（需要在数据库中预置一个 type='realtime' 的模型）
        # 这里示例使用名称查找，也可以直接通过模型ID
        model_cfg = await ConfigCache().get_model_by_name("realtime_model")
        if not model_cfg:
            # 如果没有配置，尝试使用默认 OpenAI 兼容模型
            logger.warning("Realtime model not configured, using echo fallback")
            return

        try:
            self._realtime_model = OpenAIRealtimeModel(
                model=model_cfg["model_name"],
                api_key=model_cfg["api_key"],
                base_url=model_cfg["base_url"],
                instructions="You are a helpful voice assistant. Respond concisely.",
            )
            logger.info("Realtime model initialized", model=model_cfg["model_name"])
        except Exception as e:
            logger.error("Failed to initialize realtime model", error=str(e))
            self._realtime_model = None

    async def process_audio_chunk(self, audio_b64: str, is_final: bool) -> Dict[str, Any]:
        """处理音频块"""
        if not self._realtime_model:
            # 回声测试模拟
            if audio_b64:
                # 简单回声，返回相同音频（实际生产环境应返回TTS合成的音频）
                return {
                    "status": "success",
                    "text": "echo",
                    "reply": "This is an echo response (real-time model not configured).",
                    "audio_stream": None  # 无音频流
                }
            return {"status": "buffering"}

        try:
            audio_bytes = base64.b64decode(audio_b64) if audio_b64 else b""

            if audio_bytes:
                await self._realtime_model.send_audio(audio_bytes)
            if is_final:
                await self._realtime_model.send_audio_end()

            # 注意：实际使用时需要监听模型的事件，这里简化处理
            # 完整实现需要异步迭代响应，参考 AgentScope 文档
            return {
                "status": "success",
                "text": "processed",
                "reply": "Response from realtime model",
                "audio_stream": None
            }
        except Exception as e:
            logger.error("Realtime processing error", error=str(e))
            return {"status": "error", "message": str(e)}

    async def interrupt(self):
        self._interrupted = True
        if self._realtime_model:
            try:
                await self._realtime_model.cancel_response()
            except Exception:
                pass

    async def close(self):
        if self._realtime_model:
            try:
                await self._realtime_model.close()
            except Exception:
                pass


class RealtimeSessionManager:
    """实时会话管理器"""
    def __init__(self):
        self.sessions: Dict[str, RealtimeSession] = {}

    async def create_session(self, agent_id: int, asr_config: Dict, tts_config: Dict, enable_trace: bool = False) -> str:
        session_id = f"rt_{uuid.uuid4().hex[:8]}"
        session = RealtimeSession(session_id, agent_id, asr_config, tts_config, enable_trace)
        await session.initialize()
        self.sessions[session_id] = session
        return session_id

    async def get_session(self, session_id: str) -> Optional[RealtimeSession]:
        return self.sessions.get(session_id)

    async def close_session(self, session_id: str):
        if session_id in self.sessions:
            await self.sessions[session_id].close()
            del self.sessions[session_id]