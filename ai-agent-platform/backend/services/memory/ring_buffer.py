# backend/services/memory/ring_buffer.py
from typing import List, Optional, Dict, Any
from backend.core.logger import logger
from backend.services.memory.base import BaseMemoryAdapter

class RingBufferMemory(BaseMemoryAdapter):
    """
    短期记忆：环形缓冲区 (Ring Buffer)
    仅保留最近 N 轮对话，不持久化，内存级操作
    """
    def __init__(self, window_size: int = 5):
        self.window_size = window_size
        logger.info(f"RingBufferMemory initialized, window_size={window_size}")

    async def get_context(self, agent_id: int, query: str = None, history: List[Dict] = None, **kwargs) -> List[Dict[str, Any]]:
        """
        从传入的完整历史中截取最近的窗口数据
        注意：AgentScope 通常在外部维护历史，这里做切片处理
        """
        if not history:
            return []
        # 取最后 window_size * 2 条消息 (user + assistant)
        return history[-(self.window_size * 2):]

    async def store_fragment(self, agent_id: int, content: str, metadata: Dict[str, Any]):
        """环形缓冲无需显式存储，依赖外部状态管理"""
        pass

    async def compress_history(self, agent_id: int, history: List[Dict]) -> str:
        return ""