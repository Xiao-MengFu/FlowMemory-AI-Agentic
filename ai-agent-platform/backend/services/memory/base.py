# backend/services/memory/base.py
"""
AgentScope原生记忆适配器兼容层（已废弃，保留以兼容导入）
实际记忆逻辑已迁移到AgentEngine内部使用AgentScope记忆模块
"""
from abc import ABC, abstractmethod
from typing import List, Dict, Any

class BaseMemoryAdapter(ABC):
    @abstractmethod
    async def get_context(self, agent_id: int, query: str = None, history: List[Dict] = None, **kwargs) -> List[Dict[str, Any]]:
        pass
    @abstractmethod
    async def store_fragment(self, agent_id: int, content: str, metadata: Dict[str, Any]):
        pass

class MemoryFactory:
    @staticmethod
    def create(strategy: str, config: Dict[str, Any]) -> BaseMemoryAdapter:
        # 返回一个空适配器，实际不会使用
        class DummyAdapter(BaseMemoryAdapter):
            async def get_context(self, *args, **kwargs): return []
            async def store_fragment(self, *args, **kwargs): pass
        return DummyAdapter()