# backend/api/endpoints/agents.py
import time
import json
import uuid
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel, Field
from backend.api.deps import get_db
from backend.core.logger import logger
from backend.models.schemas import AgentConfig
from backend.models.pydantic_schemas import ModelResponse, ModelListResponse
from backend.services.tool_registry import tool_registry

router = APIRouter(prefix="/agents", tags=["智能体配置中心与工具管理"])

class AgentCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    model_id: int = Field(..., description="关联的模型配置 ID")
    sys_prompt: str = Field(..., min_length=1, max_length=4000)
    tool_names: Optional[List[str]] = Field(default_factory=list)
    skill_names: Optional[List[str]] = Field(default_factory=list)
    mcp_servers: Optional[List[Dict]] = Field(default_factory=list)
    config_json: Optional[Dict] = Field(default_factory=dict, description="额外配置参数")

# ==========================================
# 1. 列表与工具路由（无路径参数）
# ==========================================
@router.get("", response_model=ModelListResponse, summary="获取智能体列表")
async def list_agents(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db)
):
    try:
        offset = (page - 1) * page_size
        result = await db.execute(select(AgentConfig).order_by(AgentConfig.created_at.desc()).offset(offset).limit(page_size))
        agents = result.scalars().all()
        count_result = await db.execute(select(func.count(AgentConfig.id)))
        return ModelListResponse(
            data=[{"id": a.id, "name": a.name, "version": a.version, "is_active": a.is_active, "created_at": a.created_at.isoformat() if a.created_at else None} for a in agents],
            total=count_result.scalar()
        )
    except Exception as e:
        logger.error("List agents failed", error=str(e))
        raise HTTPException(status_code=500, detail="获取智能体列表失败")

@router.get("/tools", response_model=ModelListResponse, summary="获取可用工具列表")
async def list_available_tools(tag: Optional[str] = Query(None, description="按标签过滤工具")):
    try:
        tools = tool_registry.list_tools(tag=tag)
        return ModelListResponse(data=tools, total=len(tools))
    except Exception as e:
        logger.error("List tools failed", error=str(e))
        raise HTTPException(status_code=500, detail="获取工具列表失败")

@router.post("/tools/register", response_model=ModelResponse, summary="动态注册工具")
async def register_tool(tool_def: Dict[str, Any], background_tasks: BackgroundTasks):
    try:
        namespace = {}
        exec(tool_def["code"], namespace)
        func_obj = namespace.get(tool_def["name"])
        if not func_obj or not callable(func_obj):
            raise ValueError(f"Function {tool_def['name']} not found in code")
        
        tool_registry.register(
            name=tool_def["name"],
            description=tool_def.get("description", ""),
            parameters=tool_def.get("parameters"),
            tags=tool_def.get("tags", [])
        )(func_obj)
        logger.info("Tool dynamically registered", name=tool_def["name"])
        return ModelResponse(code=20001, message="工具注册成功", data={"name": tool_def["name"]})
    except Exception as e:
        logger.error("Register tool failed", error=str(e))
        raise HTTPException(status_code=400, detail=f"工具注册失败: {str(e)}")

# ==========================================
# 2. 导入/导出路由（特定路径，优先匹配）
# ==========================================
@router.post("/import", response_model=ModelResponse, status_code=201, summary="导入智能体配置")
async def import_agent(config_in: Dict[str, Any], db: AsyncSession = Depends(get_db)):
    """
    导入智能体 JSON 配置。自动清洗 ID/版本，处理名称冲突。
    """
    try:
        name = config_in.get("name", "").strip()
        if not name or "model_id" not in config_in or "sys_prompt" not in config_in:
            raise HTTPException(status_code=400, detail={"field": "config", "suggestion": "缺少必填字段: name, model_id, sys_prompt"})
        
        # 名称冲突处理：自动追加 _copy
        result = await db.execute(select(AgentConfig).where(AgentConfig.name == name))
        if result.scalar_one_or_none():
            name = f"{name}_copy_{uuid.uuid4().hex[:6]}"
            
        db_agent = AgentConfig(
            name=name,
            config_json={
                "model_id": config_in["model_id"],
                "sys_prompt": config_in["sys_prompt"],
                "tool_names": config_in.get("tool_names", []),
                "mcp_servers": config_in.get("mcp_servers", []),
                **(config_in.get("config_json", {}))
            },
            version=1,
            is_active=True
        )
        db.add(db_agent)
        await db.commit()
        await db.refresh(db_agent)
        
        logger.info("Agent imported", agent_id=db_agent.id, name=name)
        return ModelResponse(code=20001, message="配置导入成功", data={"id": db_agent.id, "name": name, "version": 1})
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error("Import agent failed", error=str(e))
        raise HTTPException(status_code=500, detail="导入智能体配置失败")

@router.get("/{agent_id}/export", summary="导出智能体配置")
async def export_agent(agent_id: int, db: AsyncSession = Depends(get_db)):
    """导出智能体完整配置为 JSON 文件（浏览器直接下载）"""
    try:
        result = await db.execute(select(AgentConfig).where(AgentConfig.id == agent_id))
        agent = result.scalar_one_or_none()
        if not agent:
            raise HTTPException(status_code=404, detail={"field": "agent_id", "suggestion": "智能体不存在"})
        
        export_data = {
            "name": agent.name,
            "model_id": agent.config_json.get("model_id"),
            "sys_prompt": agent.config_json.get("sys_prompt", ""),
            "tool_names": agent.config_json.get("tool_names", []),
            "mcp_servers": agent.config_json.get("mcp_servers", []),
            "config_json": agent.config_json,
            "exported_at": time.time()
        }
        return JSONResponse(
            content=export_data,
            headers={"Content-Disposition": f"attachment; filename={agent.name.replace(' ', '_')}.json"}
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Export agent failed", agent_id=agent_id, error=str(e))
        raise HTTPException(status_code=500, detail="导出配置失败")

# ==========================================
# 3. CRUD 路由（通用路径参数，放最后）
# ==========================================
@router.post("", response_model=ModelResponse, status_code=201, summary="创建智能体配置")
async def create_agent(agent_in: AgentCreate, db: AsyncSession = Depends(get_db)):
    try:
        result = await db.execute(select(AgentConfig).where(AgentConfig.name == agent_in.name))
        if result.scalar_one_or_none():
            raise HTTPException(status_code=400, detail={"field": "name", "suggestion": "智能体名称已存在"})
        
        db_agent = AgentConfig(name=agent_in.name, config_json=agent_in.model_dump(exclude={"name"}), version=1, is_active=True)
        db.add(db_agent)
        await db.commit()
        await db.refresh(db_agent)
        logger.info("Agent created", agent_id=db_agent.id, name=db_agent.name)
        return ModelResponse(code=20001, message="智能体配置已保存", data={"id": db_agent.id, "name": db_agent.name, "version": 1})
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error("Create agent failed", error=str(e))
        raise HTTPException(status_code=500, detail="创建智能体配置失败")

@router.get("/{agent_id}", response_model=ModelResponse, summary="获取智能体详情")
async def get_agent(agent_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AgentConfig).where(AgentConfig.id == agent_id))
    agent = result.scalar_one_or_none()
    if not agent:
        raise HTTPException(status_code=404, detail={"field": "agent_id", "suggestion": "智能体不存在"})
    return ModelResponse(data={"id": agent.id, "name": agent.name, "config_json": agent.config_json, "version": agent.version, "is_active": agent.is_active, "created_at": agent.created_at.isoformat() if agent.created_at else None})

@router.put("/{agent_id}", response_model=ModelResponse, summary="更新智能体配置")
async def update_agent(agent_id: int, agent_in: AgentCreate, db: AsyncSession = Depends(get_db)):
    try:
        result = await db.execute(select(AgentConfig).where(AgentConfig.id == agent_id))
        db_agent = result.scalar_one_or_none()
        if not db_agent:
            raise HTTPException(status_code=404, detail={"field": "agent_id", "suggestion": "智能体不存在"})
        
        db_agent.config_json = agent_in.model_dump(exclude={"name"})
        db_agent.version += 1
        await db.commit()
        await db.refresh(db_agent)
        logger.info("Agent updated", agent_id=agent_id, version=db_agent.version)
        return ModelResponse(code=20001, message="配置已更新", data={"id": db_agent.id, "name": db_agent.name, "version": db_agent.version})
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error("Update agent failed", agent_id=agent_id, error=str(e))
        raise HTTPException(status_code=500, detail="更新智能体配置失败")

@router.delete("/{agent_id}", response_model=ModelResponse, summary="删除智能体配置")
async def delete_agent(agent_id: int, db: AsyncSession = Depends(get_db)):
    try:
        result = await db.execute(select(AgentConfig).where(AgentConfig.id == agent_id))
        db_agent = result.scalar_one_or_none()
        if not db_agent:
            raise HTTPException(status_code=404, detail={"field": "agent_id", "suggestion": "智能体不存在"})
        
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