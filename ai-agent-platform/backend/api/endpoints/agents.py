# backend/api/endpoints/agents.py
import time
import json
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func 
from pydantic import BaseModel, Field
from backend.api.deps import get_db
from backend.core.logger import logger
from backend.models.schemas import AgentConfig
from backend.models.pydantic_schemas import (
    ModelCreate, ModelUpdate, ModelResponse, ModelListResponse
)
from backend.services.agent_engine import AgentEngine
from backend.services.tool_registry import tool_registry

# router = APIRouter(prefix="/agents", tags=["智能体配置中心"])
router = APIRouter(prefix="/agent-tools", tags=["智能体工具管理"])

class AgentCreate(BaseModel):
    """创建智能体请求"""
    name: str = Field(..., min_length=1, max_length=100)
    model_id: int = Field(..., description="关联的模型配置 ID")
    sys_prompt: str = Field(..., min_length=10, max_length=4000)
    tool_names: Optional[List[str]] = Field(default_factory=list)
    mcp_servers: Optional[List[Dict]] = Field(default_factory=list)
    config_json: Optional[Dict] = Field(default_factory=dict, description="额外配置参数")

class AgentResponse(BaseModel):
    """智能体响应"""
    code: int = Field(20000)
    message: str = Field("success")
    data: Optional[Dict] = None
    timestamp: float = Field(default_factory=lambda: __import__("time").time())

@router.get("", response_model=ModelListResponse, summary="获取智能体列表")  # ✅ 响应模型改为 ModelListResponse
async def list_agents(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db)
):
    """分页获取智能体配置列表"""
    try:
        offset = (page - 1) * page_size
        result = await db.execute(
            select(AgentConfig)
            .order_by(AgentConfig.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        agents = result.scalars().all()
        
        # 统计总数
        count_result = await db.execute(select(func.count(AgentConfig.id)))
        total = count_result.scalar()
        
        return ModelListResponse(  # ✅ 使用 ModelListResponse
            data=[  # ✅ data 是列表
                {
                    "id": a.id,
                    "name": a.name,
                    "version": a.version,
                    "is_active": a.is_active,
                    "created_at": a.created_at.isoformat() if a.created_at else None
                }
                for a in agents
            ],
            total=total
        )
    except Exception as e:
        logger.error("List agents failed", error=str(e))
        raise HTTPException(status_code=500, detail="获取智能体列表失败")

@router.get("/{agent_id}", response_model=ModelResponse, summary="获取智能体详情")
async def get_agent(
    agent_id: int,
    db: AsyncSession = Depends(get_db)
):
    """获取智能体配置详情（含完整 JSON）"""
    result = await db.execute(select(AgentConfig).where(AgentConfig.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail_extra={"field": "agent_id", "suggestion": "智能体不存在"})
    
    return ModelResponse(data={
        "id": agent.id,
        "name": agent.name,
        "config_json": agent.config_json,
        "version": agent.version,
        "is_active": agent.is_active,
        "created_at": agent.created_at.isoformat() if agent.created_at else None
    })

@router.post("", response_model=ModelResponse, status_code=201, summary="创建智能体配置")
async def create_agent(
    agent_in: AgentCreate,
    db: AsyncSession = Depends(get_db)
):
    """创建新的智能体配置"""
    try:
        # 检查名称唯一性
        result = await db.execute(select(AgentConfig).where(AgentConfig.name == agent_in.name))
        if result.scalar_one_or_none():
            raise HTTPException(status_code=400, detail_extra={"field": "name", "suggestion": "智能体名称已存在"})
        
        # 构建配置 JSON
        config_json = {
            "model_id": agent_in.model_id,
            "sys_prompt": agent_in.sys_prompt,
            "tool_names": agent_in.tool_names,
            "mcp_servers": agent_in.mcp_servers,
            **(agent_in.config_json or {})
        }
        
        # 创建记录
        db_agent = AgentConfig(
            name=agent_in.name,
            config_json=config_json,
            version=1,
            is_active=True
        )
        db.add(db_agent)
        await db.commit()
        await db.refresh(db_agent)
        
        logger.info("Agent created", agent_id=db_agent.id, name=db_agent.name)
        return ModelResponse(
            code=20001,
            message="智能体配置已保存",
            data={"id": db_agent.id, "name": db_agent.name, "version": 1}
        )
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error("Create agent failed", error=str(e))
        raise HTTPException(status_code=500, detail="创建智能体配置失败")

@router.put("/{agent_id}", response_model=ModelResponse, summary="更新智能体配置")
async def update_agent(
    agent_id: int,
    agent_in: AgentCreate,
    db: AsyncSession = Depends(get_db)
):
    """更新智能体配置"""
    try:
        result = await db.execute(select(AgentConfig).where(AgentConfig.id == agent_id))
        db_agent = result.scalar_one_or_none()
        if not db_agent:
            raise HTTPException(status_code=404, detail_extra={"field": "agent_id", "suggestion": "智能体不存在"})
        
        # 更新配置
        db_agent.config_json = {
            "model_id": agent_in.model_id,
            "sys_prompt": agent_in.sys_prompt,
            "tool_names": agent_in.tool_names,
            "mcp_servers": agent_in.mcp_servers,
            **(agent_in.config_json or {})
        }
        db_agent.version += 1
        
        await db.commit()
        await db.refresh(db_agent)
        
        logger.info("Agent updated", agent_id=agent_id, version=db_agent.version)
        return ModelResponse(
            code=20001,
            message="配置已更新",
            data={"id": db_agent.id, "name": db_agent.name, "version": db_agent.version}
        )
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error("Update agent failed", agent_id=agent_id, error=str(e))
        raise HTTPException(status_code=500, detail="更新智能体配置失败")

@router.delete("/{agent_id}", response_model=ModelResponse, summary="删除智能体配置")
async def delete_agent(
    agent_id: int,
    db: AsyncSession = Depends(get_db)
):
    """删除智能体配置"""
    try:
        result = await db.execute(select(AgentConfig).where(AgentConfig.id == agent_id))
        db_agent = result.scalar_one_or_none()
        if not db_agent:
            raise HTTPException(status_code=404, detail_extra={"field": "agent_id", "suggestion": "智能体不存在"})
        
        agent_name = db_agent.name
        await db.delete(db_agent)
        await db.commit()
        
        logger.info("Agent deleted", agent_id=agent_id, name=agent_name)
        return ModelResponse(code=20001, message="配置已删除", data={"id": agent_id, "name": agent_name})
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error("Delete agent failed", agent_id=agent_id, error=str(e))
        raise HTTPException(status_code=500, detail="删除智能体配置失败")

@router.get("/tools", response_model=ModelResponse, summary="获取可用工具列表")
async def list_available_tools(
    tag: Optional[str] = Query(None, description="按标签过滤工具")
):
    """获取已注册的工具列表（用于前端下拉选择）"""
    try:
        tools = tool_registry.list_tools(tag=tag)
        return ModelResponse(data=tools, total=len(tools))
    except Exception as e:
        logger.error("List tools failed", error=str(e))
        raise HTTPException(status_code=500, detail="获取工具列表失败")

@router.post("/tools/register", response_model=ModelResponse, summary="动态注册工具")
async def register_tool(
    tool_def: Dict[str, Any],
    background_tasks: BackgroundTasks
):
    """
    动态注册新工具（高级用法）
    tool_def 格式:
    {
        "name": "my_tool",
        "code": "def my_tool(x: int) -> str: return str(x*2)",
        "description": "示例工具",
        "parameters": {...}
    }
    """
    try:
        # 安全执行动态代码（生产环境需加沙箱）
        namespace = {}
        exec(tool_def["code"], namespace)
        
        func = namespace.get(tool_def["name"])
        if not func or not callable(func):
            raise ValueError(f"Function {tool_def['name']} not found in code")
        
        # 注册到中心
        tool_registry.register(
            name=tool_def["name"],
            description=tool_def.get("description", ""),
            parameters=tool_def.get("parameters"),
            tags=tool_def.get("tags", [])
        )(func)
        
        logger.info("Tool dynamically registered", name=tool_def["name"])
        return ModelResponse(code=20001, message="工具注册成功", data={"name": tool_def["name"]})
    except Exception as e:
        logger.error("Register tool failed", error=str(e))
        raise HTTPException(status_code=400, detail=f"工具注册失败: {str(e)}")