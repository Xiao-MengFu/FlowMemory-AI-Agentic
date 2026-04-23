# backend/api/endpoints/plan.py
from typing import Dict, Any
from fastapi import APIRouter, HTTPException, Body
from backend.services.plan_service import PlanService
from backend.models.pydantic_schemas import ModelResponse
from backend.core.logger import logger

router = APIRouter(prefix="/plan", tags=["自主任务规划"])

@router.post("/generate", response_model=ModelResponse, summary="生成任务计划")
async def generate_plan(payload: Dict[str, Any] = Body(...)):
    """
    接收目标描述，返回拆解后的步骤列表
    Body: { "goal": "Write a python crawler", "model_id": 1 }
    """
    goal = payload.get("goal")
    model_id = payload.get("model_id", 1)
    
    if not goal:
        raise HTTPException(status_code=400, detail="Goal is required")
        
    steps = await PlanService.generate_plan(goal, model_id)
    return ModelResponse(data={"steps": steps})

@router.post("/execute_step", response_model=ModelResponse, summary="执行单个步骤")
async def execute_step(payload: Dict[str, Any] = Body(...)):
    """
    模拟执行步骤（实际项目中此处应调用对应的 Agent/Tool）
    Body: { "step_id": "step_1", "context": {...} }
    """
    step_id = payload.get("step_id")
    # TODO: 在此处集成 PipelineEngine 或 AgentEngine 来实际执行该步骤
    logger.info(f"Executing step: {step_id}")
    return ModelResponse(data={"status": "completed", "step_id": step_id, "message": "Step executed successfully"})