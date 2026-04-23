# backend/api/endpoints/tracing.py
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.api.deps import get_db
from backend.models.schemas import ExecutionTrace
from backend.models.pydantic_schemas import ModelResponse
from backend.core.logger import logger

router = APIRouter(prefix="/tracing", tags=["执行追踪查询"])

@router.get("/{session_id}", response_model=ModelResponse, summary="获取会话的执行追踪记录")
async def get_session_traces(
    session_id: str,
    db: AsyncSession = Depends(get_db)
):
    try:
        result = await db.execute(
            select(ExecutionTrace)
            .where(ExecutionTrace.session_id == session_id)
            .order_by(ExecutionTrace.step_index)
        )
        traces = result.scalars().all()
        
        steps = [
            {
                "id": t.id,
                "step_index": t.step_index,
                "step_type": t.step_type,
                "input_data": t.input_data,
                "output_data": t.output_data,
                "token_usage": t.token_usage,
                "latency_ms": t.latency_ms,
                "timestamp": t.timestamp.isoformat() if t.timestamp else None
            }
            for t in traces
        ]
        
        return ModelResponse(data={"session_id": session_id, "steps": steps})
    except Exception as e:
        logger.error("Get traces failed", error=str(e))
        raise HTTPException(status_code=500, detail="获取追踪记录失败")