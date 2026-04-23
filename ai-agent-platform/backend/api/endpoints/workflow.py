# backend/api/endpoints/workflow.py
import json
from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Form, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.api.deps import get_db
from backend.models.schemas import AgentConfig
from backend.models.pydantic_schemas import ModelResponse
from backend.services.multi_agent.router import MultiAgentRouter
from backend.core.logger import logger

router = APIRouter(prefix="/workflow", tags=["多智能体协同与工作流"])

# 全局路由实例（生产环境应改用依赖注入/单例池）
router_engine = MultiAgentRouter()

@router.post("/configure", response_model=ModelResponse, summary="配置多智能体路由")
async def configure_workflow(
    router_id: int = Form(...),
    sub_agents_json: str = Form(..., description="JSON: {'coder': {'id': 2, 'desc': '编程专家'}}"),
    routing_prompt: str = Form(...),
    db: AsyncSession = Depends(get_db)
):
    try:
        sub_agents = json.loads(sub_agents_json)
        router_cfg = {"id": router_id}
        router_engine.configure_router(router_cfg, sub_agents, routing_prompt)
        return ModelResponse(code=20001, message="工作流路由配置成功")
    except Exception as e:
        logger.error("Workflow config failed", error=str(e))
        raise HTTPException(status_code=400, detail=f"配置失败: {str(e)}")

@router.post("/route", response_model=ModelResponse, summary="执行意图路由")
async def execute_route(
    query: str = Form(...),
    session_id: str = Form(..., description="当前会话ID")
):
    try:
        result = await router_engine.route_task(query, session_id)
        return ModelResponse(data=result)
    except Exception as e:
        logger.error("Route execution failed", error=str(e))
        raise HTTPException(status_code=500, detail="路由失败")

@router.post("/handoff", response_model=ModelResponse, summary="执行顺序交接链")
async def execute_handoff(
    chain_json: str = Form(..., description="JSON数组: ['coder', 'reviewer']"),
    initial_query: str = Form(...),
    session_id: str = Form(...)
):
    try:
        chain = json.loads(chain_json)
        result = await router_engine.execute_handoff_chain(chain, initial_query, session_id)
        return ModelResponse(data=result)
    except Exception as e:
        logger.error("Handoff execution failed", error=str(e))
        raise HTTPException(status_code=500, detail="交接链执行失败")