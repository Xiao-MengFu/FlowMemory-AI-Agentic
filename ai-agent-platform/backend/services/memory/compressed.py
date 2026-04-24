# backend/services/memory/compressed.py
from typing import List, Dict, Any
from backend.core.logger import logger
from backend.services.memory.base import BaseMemoryAdapter
from backend.services.vlm_service import VLMService

class CompressedMemory(BaseMemoryAdapter):
    """
    上下文压缩记忆适配器
    当历史对话超出字符阈值时，调用 LLM 生成摘要，保留核心事实与意图
    """
    def __init__(self, config: Dict[str, Any] = None):
        config = config or {}
        self.llm_model_id = config.get("llm_model_id")
        self.max_context_len = config.get("max_context_length", 4000)

    async def get_context(self, agent_id: int, query: str = None, **kwargs) -> List[Dict[str, Any]]:
        history = kwargs.get("history", [])
        if not history: return []

        total_chars = sum(len(str(m.get("content", ""))) for m in history)
        if total_chars <= self.max_context_len:
            return history

        summary = await self._summarize(history[:-2])
        recent = history[-2:]
        return [{"role": "system", "content": f"【历史对话摘要】\n{summary}\n\n请基于摘要与最新对话继续。"}] + recent

    async def _summarize(self, history_to_compress: List[Dict]) -> str:
        if not self.llm_model_id: return "历史记录过长，未启用摘要模型。"
        text_hist = "\n".join([f"{m.get('role')}: {m.get('content')}" for m in history_to_compress[:30]])
        prompt = f"请简明扼要地总结以下对话的核心信息、用户偏好与已达成共识的结论（200字以内）：\n{text_hist}"
        
        try:
            msgs = [{"role": "user", "content": [{"type": "text", "text": prompt}]}]
            summary = ""
            async for token in VLMService.chat_completion(model_id=self.llm_model_id, messages=msgs, stream=False):
                summary += token
            return summary
        except Exception as e:
            logger.error("Memory compression failed", error=str(e))
            return "摘要生成失败。"

    async def store_fragment(self, agent_id: int, content: str, metadata: Dict[str, Any]):
        pass

    async def compress_history(self, agent_id: int, history: List[Dict]) -> str:
        return await self._summarize(history)