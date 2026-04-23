import asyncio
import base64
import json
import uuid
from typing import Dict, Optional, Any
from backend.core.logger import logger
from backend.services.agent_engine import AgentEngine

class RealtimeSession:
    """单次实时对话会话"""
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
        self._history: list = []  # 维护当前会话上下文

    async def process_audio_chunk(self, audio_b64: str, is_final: bool) -> Dict[str, Any]:
        """处理音频块（模拟 ASR -> Agent -> TTS 链路）"""
        if not audio_b64:
            return {"status": "empty"}

        # 🔹 1. 解码并缓存音频（实际应送入 ASR 流式端点）
        chunk_bytes = base64.b64decode(audio_b64)
        self._audio_buffer.extend(chunk_bytes)

        if not is_final:
            return {"status": "buffering", "buffer_size": len(self._audio_buffer)}

        # 🔹 2. 触发 ASR 转写（此处为占位，后续替换为 SiliconFlow/OpenAI Realtime API）
        recognized_text = await self._mock_asr(self._audio_buffer)
        self._audio_buffer.clear()
        if not recognized_text.strip():
            return {"status": "no_speech"}

        # 🔹 3. 调用 Agent 推理
        try:
            if not self.engine._agent:
                # 懒加载 Agent（实际项目应在 init 时预构建）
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

            # 🔹 4. TTS 合成（此处返回文本，前端可调用浏览器 TTS 或后端 TTS 服务）
            return {
                "status": "success",
                "text": recognized_text,
                "reply": reply_text,
                "trace_enabled": self.enable_trace
            }
        except Exception as e:
            logger.error("Realtime agent run failed", error=str(e))
            return {"status": "error", "message": str(e)}

    async def interrupt(self):
        """打断当前生成/播报"""
        self._interrupt_event.set()

    async def _mock_asr(self, audio_bytes: bytes) -> str:
        """🔹 占位：模拟语音转文本。实际应替换为流式 ASR 客户端"""
        # 示例：固定返回测试文本，或根据字节长度生成随机句子
        import random
        demos = ["今天天气怎么样？", "帮我写一段 Python 代码", "解释一下什么是大模型", "讲个笑话"]
        return random.choice(demos)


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
            await session.interrupt()
            logger.info("Realtime session closed", session_id=session_id)