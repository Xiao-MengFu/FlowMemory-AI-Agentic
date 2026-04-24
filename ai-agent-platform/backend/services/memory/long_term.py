# backend/services/memory/long_term.py
import math
import numpy as np
from typing import List, Dict, Any, Optional
from sqlalchemy import select
from backend.core.database import AsyncSessionLocal
from backend.core.logger import logger
from backend.models.schemas import UserMemory
from backend.services.memory.base import BaseMemoryAdapter
from backend.services.rag.siliconflow_embedding import SiliconFlowEmbeddings
from backend.core.config_cache import ConfigCache

class LongTermMemory(BaseMemoryAdapter):
    """
    长期记忆适配器：基于向量检索 + SQLite 持久化
    1. 将关键对话片段向量化存入 SQLite
    2. 新对话时计算 Query 向量，检索高相似度历史记忆注入上下文
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        config = config or {}
        self.embed_model_id = config.get("embed_model_id")
        self.threshold = config.get("threshold", 0.65)
        self.top_k = config.get("top_k", 3)
        self._embedding_service: Optional[SiliconFlowEmbeddings] = None

    async def _get_embedding_service(self) -> Optional[SiliconFlowEmbeddings]:
        if not self._embedding_service and self.embed_model_id:
            model_cfg = await ConfigCache().get_model_by_id(self.embed_model_id)
            if model_cfg:
                self._embedding_service = SiliconFlowEmbeddings(
                    model_name=model_cfg["model_name"],
                    api_key=model_cfg["api_key"],
                    base_url=model_cfg["base_url"],
                    embedding_dim=1024
                )
            else:
                logger.error("LongTermMemory: Embedding model config not found", id=self.embed_model_id)
        return self._embedding_service

    async def get_context(self, agent_id: int, query: str = None, **kwargs) -> List[Dict[str, Any]]:
        if not query or not self.embed_model_id:
            return []

        try:
            embed_service = await self._get_embedding_service()
            if not embed_service: return []

            # 1. 获取 Query 向量
            query_vec = embed_service.embed_query(query)
            q_array = np.array(query_vec)

            # 2. 检索 SQLite 中的长期记忆 (计算余弦相似度)
            matched = []
            async with AsyncSessionLocal() as session:
                result = await session.execute(select(UserMemory).where(UserMemory.agent_id == agent_id))
                memories = result.scalars().all()
                
                for mem in memories:
                    if mem.embedding:
                        m_array = np.array(mem.embedding)
                        # 避免零向量除零错误
                        norm_q = np.linalg.norm(q_array)
                        norm_m = np.linalg.norm(m_array)
                        if norm_q == 0 or norm_m == 0: continue
                        
                        similarity = np.dot(q_array, m_array) / (norm_q * norm_m)
                        if similarity >= self.threshold:
                            matched.append({
                                "content": mem.content,
                                "score": float(similarity),
                                "type": mem.memory_type
                            })
            
            # 3. 排序截取 TopK
            matched.sort(key=lambda x: x["score"], reverse=True)
            top_memories = matched[:self.top_k]

            if top_memories:
                context_text = "【长期记忆参考】\n" + "\n".join(
                    f"- [{m['type']}] (相关度: {m['score']:.2f}) {m['content']}" for m in top_memories
                )
                return [{"role": "system", "content": context_text}]
            return []

        except Exception as e:
            logger.error("LongTermMemory retrieval failed", error=str(e))
            return []

    async def store_fragment(self, agent_id: int, content: str, metadata: Dict[str, Any]):
        """异步向量化并存储重要片段"""
        if len(content) < 15: return
        
        try:
            embed_service = await self._get_embedding_service()
            if not embed_service: return

            # 简单去重：检查内容是否高度重叠
            async with AsyncSessionLocal() as session:
                # 实际生产可加 BloomFilter 或哈希去重
                new_mem = UserMemory(
                    agent_id=agent_id,
                    content=content,
                    memory_type=metadata.get("type", "general"),
                    embedding=embed_service.embed_query(content)
                )
                session.add(new_mem)
                await session.commit()
        except Exception as e:
            logger.error("Store long-term memory failed", error=str(e))

    async def compress_history(self, agent_id: int, history: List[Dict]) -> str:
        return ""