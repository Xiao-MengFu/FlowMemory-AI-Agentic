# backend/services/memory/compressed.py
from typing import List, Dict, Any
from backend.core.logger import logger
from backend.services.memory.base import BaseMemoryAdapter
from backend.services.vlm_service import VLMService

class CompressedMemory(BaseMemoryAdapter):
    """
    上下文压缩记忆适配器
    当历史对话超出阈值时，调用 LLM 生成摘要，保留核心事实与意图，大幅降低 Token 消耗。
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        config = config or {}
        self.llm_model_id = config.get("llm_model_id")
        self.max_length = config.get("max_length", 4000) # 字符数阈值

    async def get_context(self, agent_id: int, query: str = None, history: List[Dict] = None, **kwargs) -> List[Dict[str, Any]]:
        if not history: return []

        total_chars = sum(len(str(m.get("content", ""))) for m in history)
        if total_chars <= self.max_length:
            return history

        # 触发压缩：保留最近 2 轮对话，压缩更早的部分
        summary = await self._summarize(history[:-2])
        recent = history[-2:]
        return [{"role": "system", "content": f"【历史对话摘要】\n{summary}\n\n请基于摘要与最新对话继续。"}] + recent

    async def _summarize(self, history_to_compress: List[Dict]) -> str:
        if not self.llm_model_id: return "历史记录过长，未启用摘要模型。"
        
        text_history = "\n".join([
            f"{m.get('role')}: {m.get('content')}" 
            for m in history_to_compress[:30] # 截取前30条避免 prompt 过长
        ])
        
        prompt = f"请简明扼要地总结以下对话的核心信息、用户偏好与已达成共识的结论（200字以内）：\n{text_history}"
        
        try:
            messages = [{"role": "user", "content": [{"type": "text", "text": prompt}]}]
            summary = ""
            async for token in VLMService.chat_completion(model_id=self.llm_model_id, messages=messages, stream=False):
                summary += token
            return summary
        except Exception as e:
            logger.error("Memory compression failed", error=str(e))
            return "摘要生成失败。"

    async def store_fragment(self, agent_id: int, content: str, metadata: Dict[str, Any]):
        pass # 压缩策略依赖实时摘要，无需独立存储