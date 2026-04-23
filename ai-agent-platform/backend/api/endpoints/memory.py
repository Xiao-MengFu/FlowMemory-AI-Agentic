# backend/api/endpoints/memory.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from backend.api.deps import get_db
from backend.models.pydantic_schemas import ModelResponse
from backend.services.memory.ring_buffer import RingBufferMemory
from backend.core.logger import logger

router = APIRouter(prefix="/memory", tags=["记忆系统管理"])
memory_adapters = {} # 简易工厂缓存

@router.get("/strategies", response_model=ModelResponse)
async def get_strategies():
    return ModelResponse(data=[
        {"id": "ring_buffer", "name": "固定窗口 (RingBuffer)", "desc": "保留最近 N 轮对话，低延迟"},
        {"id": "long_term", "name": "长期记忆 (LongTerm)", "desc": "向量检索+SQLite持久化 (开发中)"},
        {"id": "compressed", "name": "上下文压缩 (Compressed)", "desc": "LLM 自动摘要历史 (开发中)"}
    ])

@router.get("/{agent_id}", response_model=ModelResponse)
async def get_memory_context(agent_id: int, db: AsyncSession = Depends(get_db)):
    adapter = memory_adapters.get(agent_id) or RingBufferMemory(window_size=10)
    memory_adapters.setdefault(agent_id, adapter)
    context = await adapter.get_context(agent_id)
    return ModelResponse(data={"strategy": "ring_buffer", "messages": context, "count": len(context)})

@router.post("/{agent_id}/clear", response_model=ModelResponse)
async def clear_memory(agent_id: int, db: AsyncSession = Depends(get_db)):
    adapter = memory_adapters.get(agent_id)
    if adapter: await adapter.clear_history(agent_id)
    return ModelResponse(message="记忆已清空")