# backend/api/endpoints/pipeline.py
from typing import Dict, Any
from fastapi import APIRouter, HTTPException, Body
from backend.services.pipeline_engine import PipelineEngine
from backend.core.logger import logger

router = APIRouter(prefix="/pipeline", tags=["高级工作流"])

@router.post("/execute", summary="执行可视化工作流")
async def execute_pipeline(
    payload: Dict[str, Any] = Body(...)
):
    """
    接收前端传来的 Pipeline 图 (Nodes/Edges) 和初始输入
    返回执行结果
    """
    try:
        graph = payload.get("graph")
        initial_inputs = payload.get("inputs", {"query": "Hello"})
        
        if not graph:
            raise ValueError("Graph is required")

        result = await PipelineEngine.execute_graph(graph, initial_inputs)
        return {"code": 20000, "data": result}
    except Exception as e:
        logger.error("Pipeline execution failed", error=str(e))
        raise HTTPException(status_code=400, detail=str(e))