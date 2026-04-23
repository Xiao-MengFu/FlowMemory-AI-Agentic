from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from datetime import date, timedelta
from backend.api.deps import get_db
from backend.models.schemas import TokenStat
from backend.models.pydantic_schemas import ModelResponse
from backend.core.logger import logger

router = APIRouter(prefix="/stats", tags=["Token 统计报表"])

@router.get("/tokens", response_model=ModelResponse, summary="获取 Token 统计")
async def get_token_stats(
    agent_id: Optional[int] = Query(None, description="智能体 ID，为空则统计全部"),
    days: int = Query(7, ge=1, le=30, description="统计最近天数"),
    db: AsyncSession = Depends(get_db)
):
    try:
        end_date = date.today()
        start_date = end_date - timedelta(days=days)
        
        query = select(
            TokenStat.stat_date,
            func.sum(TokenStat.prompt_tokens).label("total_prompt"),
            func.sum(TokenStat.completion_tokens).label("total_completion"),
            func.sum(TokenStat.total_tokens).label("total_tokens"),
            func.sum(TokenStat.request_count).label("total_requests")
        ).where(
            TokenStat.stat_date >= start_date,
            TokenStat.stat_date <= end_date
        )
        
        if agent_id:
            query = query.where(TokenStat.agent_id == agent_id)
        
        query = query.group_by(TokenStat.stat_date).order_by(TokenStat.stat_date)
        
        result = await db.execute(query)
        rows = result.all()
        
        daily_stats = [
            {
                "date": row.stat_date.isoformat(),
                "prompt_tokens": row.total_prompt or 0,
                "completion_tokens": row.total_completion or 0,
                "total_tokens": row.total_tokens or 0,
                "request_count": row.total_requests or 0
            }
            for row in rows
        ]
        
        # 计算总计
        total = {
            "prompt_tokens": sum(s["prompt_tokens"] for s in daily_stats),
            "completion_tokens": sum(s["completion_tokens"] for s in daily_stats),
            "total_tokens": sum(s["total_tokens"] for s in daily_stats),
            "request_count": sum(s["request_count"] for s in daily_stats),
            "estimated_cost": sum(s["total_tokens"] for s in daily_stats) * 0.01 / 1000  # $0.01/1K tokens
        }
        
        return ModelResponse(data={
            "period": {"start": start_date.isoformat(), "end": end_date.isoformat()},
            "daily": daily_stats,
            "total": total
        })
    except Exception as e:
        logger.error("Get token stats failed", error=str(e))
        raise HTTPException(status_code=500, detail="获取统计失败")