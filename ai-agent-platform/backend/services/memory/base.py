from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from backend.models.schemas import MemoryStrategy

class BaseMemoryAdapter(ABC):
    """
    记忆适配器抽象基类
    定义记忆系统的统一接口，支持 RingBuffer, LongTerm, Compressed 等策略
    """
    @abstractmethod
    async def get_context(self, agent_id: int, query: str = None, **kwargs) -> List[Dict[str, Any]]:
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
    """记忆工厂：根据策略名称实例化对应的适配器"""
    @staticmethod
    def create(strategy: str, config: Dict[str, Any]) -> BaseMemoryAdapter:
        from backend.services.memory.ring_buffer import RingBufferMemory
        # 后续可扩展 LongTermMemory 和 CompressedMemory
        
        if strategy == MemoryStrategy.RING_BUFFER.value:
            return RingBufferMemory(
                window_size=config.get('window_size', 5)
            )
        elif strategy == MemoryStrategy.LONG_TERM.value:
            # Placeholder for future implementation
            raise NotImplementedError("LongTermMemory not implemented in Phase 4")
        elif strategy == MemoryStrategy.COMPRESSED.value:
            # Placeholder for future implementation
            raise NotImplementedError("CompressedMemory not implemented in Phase 4")
        else:
            raise ValueError(f"Unknown memory strategy: {strategy}")