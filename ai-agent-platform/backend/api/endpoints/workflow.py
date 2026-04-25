# backend/api/endpoints/workflow.py
import json
from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Form
from backend.services.multi_agent.router import MultiAgentOrchestrator
from backend.core.logger import logger

router = APIRouter(prefix="/workflow", tags=["多智能体协同"])
orchestrator = MultiAgentOrchestrator()

@router.post("/configure")
async def configure_workflow(
    router_id: int = Form(...),
    sub_agents_json: str = Form(...),
    routing_prompt: str = Form(...),
):
    try:
        sub_agents = json.loads(sub_agents_json)
        await orchestrator.configure_router(
            router_config={"id": router_id, "model_id": 1},  # 默认模型ID为1
            sub_agents_map=sub_agents,
            routing_prompt=routing_prompt
        )
        return {"code": 20001, "message": "工作流配置成功"}
    except Exception as e:
        logger.error("Workflow config failed", error=str(e))
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/route")
async def execute_route(query: str = Form(...), session_id: str = Form(...)):
    try:
        result = await orchestrator.route_task(query, session_id)
        return {"code": 20000, "data": result}
    except Exception as e:
        logger.error("Route execution failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/handoff")
async def execute_handoff(
    chain_json: str = Form(...),
    initial_query: str = Form(...),
    session_id: str = Form(...)
):
    try:
        chain = json.loads(chain_json)
        result = await orchestrator.execute_handoff_chain(chain, initial_query, session_id)
        return {"code": 20000, "data": result}
    except Exception as e:
        logger.error("Handoff execution failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))