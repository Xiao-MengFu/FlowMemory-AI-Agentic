# backend/services/memory/base.py
from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from backend.models.schemas import MemoryStrategy

class BaseMemoryAdapter(ABC):
    """记忆适配器抽象基类"""
    
    @abstractmethod
    async def get_context(self, agent_id: int, query: str = None, history: List[Dict] = None, **kwargs) -> List[Dict[str, Any]]:
        """获取记忆上下文"""
        pass

    @abstractmethod
    async def store_fragment(self, agent_id: int, content: str, metadata: Dict[str, Any]):
        """存储记忆片段"""
        pass

    @abstractmethod
    async def compress_history(self, agent_id: int, history: List[Dict]) -> str:
        """压缩历史记忆（针对 Compressed 策略）"""
        pass

class MemoryFactory:
    """记忆工厂：根据策略动态实例化适配器"""
    
    @staticmethod
    def create(strategy: str, config: Dict[str, Any]) -> BaseMemoryAdapter:
        from backend.services.memory.ring_buffer import RingBufferMemory
        from backend.services.memory.long_term import LongTermMemory
        from backend.services.memory.compressed import CompressedMemory
        
        if strategy == MemoryStrategy.RING_BUFFER.value:
            return RingBufferMemory(window_size=config.get('window_size', 5))
        
        elif strategy == MemoryStrategy.LONG_TERM.value:
            # 🔹 Phase 4 完成：实例化 LongTerm 记忆适配器
            return LongTermMemory(
                embed_model_id=config.get('embed_model_id'),
                retrieval_threshold=config.get('retrieval_threshold', 0.65)
            )
        
        elif strategy == MemoryStrategy.COMPRESSED.value:
            # 🔹 Phase 4 完成：实例化 Compressed 记忆适配器
            return CompressedMemory(
                llm_model_id=config.get('llm_model_id'),
                max_context_length=config.get('max_context_length', 4000)
            )
            
        else:
            raise ValueError(f"Unknown memory strategy: {strategy}")