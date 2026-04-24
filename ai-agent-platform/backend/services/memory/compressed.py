# backend/services/memory/compressed.py
from typing import List, Dict, Any
from backend.core.logger import logger
from backend.services.memory.base import BaseMemoryAdapter
from backend.services.vlm_service import VLMService

class CompressedMemory(BaseMemoryAdapter):
    """
    上下文压缩记忆适配器
    当历史对话超过设定长度时，调用 LLM 对旧历史进行摘要，保留核心信息。
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        config = config or {}
        self.llm_model_id = config.get('llm_model_id')
        self.max_context_length = config.get('max_context_length', 4000) # 字符数阈值

    async def get_context(self, agent_id: int, query: str = None, history: List[Dict] = None, **kwargs) -> List[Dict[str, Any]]:
        """
        获取压缩后的上下文
        1. 如果历史较短，直接返回
        2. 如果历史过长，摘要前 80%，保留最近 20%
        """
        if not history:
            return []

        # 计算历史总字符数
        history_len = sum(len(str(m.get("content", ""))) for m in history)
        
        if history_len <= self.max_context_length:
            return history

        # 执行压缩
        summary_text = await self._summarize_history(history[:-2]) # 排除最后一条，保持当前交互连贯
        recent_context = history[-2:] if len(history) >= 2 else history
        
        # 返回摘要作为 System 提示
        return [{"role": "system", "content": f"【历史对话摘要】\n{summary_text}\n\n基于以上摘要和最近对话继续。"}] + recent_context

    async def _summarize_history(self, history_to_summarize: List[Dict]) -> str:
        """调用 VLMService 进行摘要"""
        if not self.llm_model_id:
            return "历史对话过长，未生成摘要。"

        # 构建摘要 Prompt
        summary_input = "Summarize the following conversation history concisely, preserving key facts, decisions, and user preferences:\n\n"
        for msg in history_to_summarize:
            role = msg.get('role', 'unknown')
            content = msg.get('content', '')
            # 提取纯文本
            if isinstance(content, list):
                text_blocks = [b.get('text', '') for b in content if isinstance(b, dict) and b.get('type') == 'text']
                content = "\n".join(text_blocks)
            summary_input += f"{role}: {content}\n"

        try:
            messages = [{"role": "user", "content": [{"type": "text", "text": summary_input}]}]
            summary = ""
            async for chunk in VLMService.chat_completion(
                model_id=self.llm_model_id, 
                messages=messages, 
                stream=False
            ):
                summary += chunk
            return summary
        except Exception as e:
            logger.error("CompressedMemory summarization failed", error=str(e))
            return "摘要生成失败，请忽略历史记录。"

    async def store_fragment(self, agent_id: int, content: str, metadata: Dict[str, Any]):
        pass # 压缩策略通常不显式存储片段，依靠实时摘要