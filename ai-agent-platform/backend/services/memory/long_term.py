# backend/services/memory/long_term.py
import json
import math
from typing import List, Dict, Any, Optional
import numpy as np
from sqlalchemy import select
from backend.core.database import AsyncSessionLocal
from backend.core.logger import logger
from backend.models.schemas import UserMemory
from backend.services.memory.base import BaseMemoryAdapter
from backend.services.rag.siliconflow_embedding import SiliconFlowEmbeddings
from backend.core.config_cache import ConfigCache

class LongTermMemory(BaseMemoryAdapter):
    """
    长期记忆适配器
    基于 SQLite 存储向量，利用余弦相似度检索相关历史记忆，注入系统提示词。
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        config = config or {}
        self.embed_model_id = config.get('embed_model_id')
        self.retrieval_threshold = config.get('retrieval_threshold', 0.65)
        self.top_k = config.get('top_k', 3)
        self._embedding_service: Optional[SiliconFlowEmbeddings] = None

    async def _get_embedding_service(self) -> SiliconFlowEmbeddings:
        if not self._embedding_service and self.embed_model_id:
            model_cfg = await ConfigCache().get_model_by_id(self.embed_model_id)
            if model_cfg:
                self._embedding_service = SiliconFlowEmbeddings(
                    model_name=model_cfg['model_name'],
                    api_key=model_cfg['api_key'],
                    base_url=model_cfg['base_url']
                )
            else:
                raise ValueError(f"LongTermMemory: Embedding model {self.embed_model_id} not found.")
        return self._embedding_service

    async def get_context(self, agent_id: int, query: str = None, history: List[Dict] = None, **kwargs) -> List[Dict[str, Any]]:
        """
        获取长期记忆上下文
        检索相关记忆并格式化为 System 提示词块
        """
        if not query or not self.embed_model_id:
            return []

        try:
            # 1. 获取 Query 向量
            embed_service = await self._get_embedding_service()
            if not embed_service: return []
            
            query_vec = embed_service.embed_query(query)
            query_np = np.array(query_vec)

            # 2. 从 SQLite 检索所有相关记忆 (过滤 threshold)
            matched_memories = []
            async with AsyncSessionLocal() as session:
                # 简单起见全表扫描计算 (生产环境应使用 pgvector/milvus)
                result = await session.execute(select(UserMemory).where(UserMemory.agent_id == agent_id))
                memories = result.scalars().all()
                
                for mem in memories:
                    if mem.embedding:
                        mem_vec = np.array(mem.embedding)
                        # 计算余弦相似度
                        similarity = np.dot(query_np, mem_vec) / (np.linalg.norm(query_np) * np.linalg.norm(mem_vec))
                        
                        if similarity >= self.retrieval_threshold:
                            matched_memories.append({
                                'score': float(similarity),
                                'content': mem.content,
                                'type': mem.memory_type
                            })

            # 3. 排序取 TopK
            matched_memories.sort(key=lambda x: x['score'], reverse=True)
            top_memories = matched_memories[:self.top_k]

            if top_memories:
                context_text = "【相关历史记忆】\n" + "\n".join(
                    [f"- [{m['type']}] (相关度: {m['score']:.2f}) {m['content']}" for m in top_memories]
                )
                # 作为 System 消息返回，后续在 AgentEngine 中注入 Prompt
                return [{"role": "system", "content": context_text}]
            
            return []

        except Exception as e:
            logger.error("LongTermMemory retrieval failed", error=str(e))
            return []

    async def store_fragment(self, agent_id: int, content: str, metadata: Dict[str, Any]):
        """存储记忆片段（向量持久化）"""
        if len(content) < 10: return # 忽略太短的片段

        try:
            embed_service = await self._get_embedding_service()
            if not embed_service: return

            # 检查是否重复 (简单的包含检查)
            async with AsyncSessionLocal() as session:
                # 实际项目中可做哈希去重
                # 这里直接入库
                new_mem = UserMemory(
                    agent_id=agent_id,
                    content=content,
                    memory_type=metadata.get("type", "general"),
                    embedding=embed_service.embed_query(content)
                )
                session.add(new_mem)
                await session.commit()
        except Exception as e:
            logger.error("LongTermMemory store failed", error=str(e))

    async def compress_history(self, agent_id: int, history: List[Dict]) -> str:
        return ""