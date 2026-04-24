# backend/services/memory/long_term.py
import numpy as np
from typing import List, Dict, Any, Optional
from sqlalchemy import select, func
from backend.core.database import AsyncSessionLocal
from backend.core.logger import logger
from backend.models.schemas import UserMemory
from backend.services.memory.base import BaseMemoryAdapter
from backend.services.rag.siliconflow_embedding import SiliconFlowEmbeddings
from backend.core.config_cache import ConfigCache

class LongTermMemory(BaseMemoryAdapter):
    """
    长期记忆适配器
    1. 向量检索：根据 Query 计算相似度，召回高相关历史片段
    2. 持久化存储：关键交互自动写入 SQLite + 向量列
    """
    def __init__(self, config: Dict[str, Any] = None):
        config = config or {}
        self.embed_model_id = config.get("embed_model_id")
        self.threshold = config.get("retrieval_threshold", 0.65)
        self.top_k = config.get("top_k", 3)
        self._embedding_service: Optional[SiliconFlowEmbeddings] = None

    async def _get_embedding_service(self) -> Optional[SiliconFlowEmbeddings]:
        if not self._embedding_service and self.embed_model_id:
            cfg = await ConfigCache().get_model_by_id(self.embed_model_id)
            if cfg:
                self._embedding_service = SiliconFlowEmbeddings(
                    model_name=cfg["model_name"],
                    api_key=cfg["api_key"],
                    base_url=cfg["base_url"],
                    embedding_dim=1024
                )
        return self._embedding_service

    async def get_context(self, agent_id: int, query: str = None, history: List[Dict] = None, **kwargs) -> List[Dict[str, Any]]:
        if not query or not self.embed_model_id:
            return history or []

        try:
            embed_svc = await self._get_embedding_service()
            if not embed_svc: return history or []

            q_vec = np.array(embed_svc.embed_query(query))
            matched = []

            async with AsyncSessionLocal() as session:
                res = await session.execute(select(UserMemory).where(UserMemory.agent_id == agent_id))
                for mem in res.scalars().all():
                    if mem.embedding:
                        m_vec = np.array(mem.embedding)
                        norm_q, norm_m = np.linalg.norm(q_vec), np.linalg.norm(m_vec)
                        if norm_q > 0 and norm_m > 0:
                            sim = np.dot(q_vec, m_vec) / (norm_q * norm_m)
                            if sim >= self.threshold:
                                matched.append({"score": float(sim), "content": mem.content, "type": mem.memory_type})

            matched.sort(key=lambda x: x["score"], reverse=True)
            top_memories = matched[:self.top_k]

            if top_memories:
                ctx_text = "【长期记忆参考】\n" + "\n".join(
                    f"- [{m['type']}] (相关度: {m['score']:.2f}) {m['content']}" for m in top_memories
                )
                # 注入为 System 消息，AgentScope 会自动合并到上下文
                return [{"role": "system", "content": ctx_text}] + (history or [])
            return history or []
        except Exception as e:
            logger.error("LongTermMemory retrieval failed", error=str(e))
            return history or []

    async def store_fragment(self, agent_id: int, content: str, metadata: Dict[str, Any]):
        if len(content) < 15: return
        try:
            embed_svc = await self._get_embedding_service()
            if not embed_svc: return
            async with AsyncSessionLocal() as session:
                session.add(UserMemory(
                    agent_id=agent_id,
                    content=content,
                    memory_type=metadata.get("type", "general"),
                    embedding=embed_svc.embed_query(content)
                ))
                await session.commit()
        except Exception as e:
            logger.error("Store long-term memory failed", error=str(e))

    async def compress_history(self, agent_id: int, history: List[Dict]) -> str:
        return ""