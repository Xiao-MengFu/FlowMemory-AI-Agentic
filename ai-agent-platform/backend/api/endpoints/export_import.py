# backend/api/endpoints/export_import.py
import json
from typing import Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, inspect
from backend.api.deps import get_db
from backend.core.logger import logger
from backend.models.schemas import Base, ModelConfig, AgentConfig, KnowledgeBase

# 尝试导入可能存在的表（如果已添加）
try:
    from backend.models.schemas import SkillConfig
    HAS_SKILL = True
except ImportError:
    HAS_SKILL = False
    SkillConfig = None

try:
    from backend.models.schemas import ToolConfig
    HAS_TOOL = True
except ImportError:
    HAS_TOOL = False
    ToolConfig = None

# 导入技能注册中心（如果存在）
try:
    from backend.services.skill_registry import skill_registry
    HAS_SKILL_REGISTRY = True
except ImportError:
    HAS_SKILL_REGISTRY = False
    skill_registry = None

from backend.services.tool_registry import tool_registry

router = APIRouter(prefix="/config", tags=["配置导入导出"])

async def export_all_configs(db: AsyncSession) -> Dict[str, Any]:
    """导出所有配置数据"""
    # 模型配置
    models_result = await db.execute(select(ModelConfig))
    models = models_result.scalars().all()
    models_data = [
        {
            "name": m.name, "type": m.type.value, "base_url": m.base_url,
            "api_key": m.api_key, "model_name": m.model_name,
            "hyperparams": m.hyperparams, "is_default": m.is_default
        }
        for m in models
    ]
    
    # 智能体配置
    agents_result = await db.execute(select(AgentConfig))
    agents = agents_result.scalars().all()
    agents_data = [
        {
            "name": a.name, "config_json": a.config_json,
            "is_active": a.is_active
        }
        for a in agents
    ]
    
    # 知识库配置
    kbs_result = await db.execute(select(KnowledgeBase))
    kbs = kbs_result.scalars().all()
    kbs_data = [
        {
            "name": kb.name, "description": kb.description,
            "vector_db_type": kb.vector_db_type, "embed_model_id": kb.embed_model_id,
            "rerank_model_id": kb.rerank_model_id, "chunk_strategy": kb.chunk_strategy,
            "chunk_size": kb.chunk_size, "overlap": kb.overlap,
            "top_k": kb.top_k, "threshold": kb.threshold,
            "vectorize_flow": kb.vectorize_flow
        }
        for kb in kbs
    ]
    
    # 技能配置（如果存在）
    skills_data = []
    if HAS_SKILL and SkillConfig is not None:
        skills_result = await db.execute(select(SkillConfig))
        skills = skills_result.scalars().all()
        skills_data = [
            {
                "name": s.name, "description": s.description,
                "skill_type": s.skill_type, "code": s.code,
                "parameters": s.parameters, "tags": s.tags
            }
            for s in skills
        ]
    
    # 工具配置（无独立表，从 tool_registry 导出元数据）
    tools_data = []
    for tool_name, tool_meta in tool_registry._tools.items():
        tools_data.append({
            "name": tool_meta["name"],
            "description": tool_meta["description"],
            "parameters": tool_meta.get("parameters", {}),
            "tags": tool_meta.get("tags", [])
        })
    
    return {
        "version": "5.0",
        "models": models_data,
        "agents": agents_data,
        "knowledge_bases": kbs_data,
        "skills": skills_data,
        "tools": tools_data
    }

async def import_all_configs(db: AsyncSession, data: Dict[str, Any], overwrite: bool = False):
    version = data.get("version", "5.0")
    logger.info(f"Importing configs from version {version}, overwrite={overwrite}")
    
    if overwrite:
        # 清空现有表（注意顺序：先删除依赖关系简单的表）
        if HAS_SKILL and SkillConfig is not None:
            await db.execute(delete(SkillConfig))
        await db.execute(delete(KnowledgeBase))
        await db.execute(delete(AgentConfig))
        await db.execute(delete(ModelConfig))
        # 如果有ToolConfig表，也可清空，但这里没有独立表
    
    # 导入模型配置
    for m in data.get("models", []):
        existing = await db.execute(select(ModelConfig).where(ModelConfig.name == m["name"]))
        if existing.scalar_one_or_none():
            if overwrite:
                await db.execute(delete(ModelConfig).where(ModelConfig.name == m["name"]))
            else:
                continue
        model = ModelConfig(
            name=m["name"], type=m["type"], base_url=m["base_url"],
            api_key=m["api_key"], model_name=m["model_name"],
            hyperparams=m.get("hyperparams", {}), is_default=m.get("is_default", False)
        )
        db.add(model)
    
    await db.flush()
    
    # 导入知识库配置
    for kb in data.get("knowledge_bases", []):
        existing = await db.execute(select(KnowledgeBase).where(KnowledgeBase.name == kb["name"]))
        if existing.scalar_one_or_none():
            if overwrite:
                await db.execute(delete(KnowledgeBase).where(KnowledgeBase.name == kb["name"]))
            else:
                continue
        kb_obj = KnowledgeBase(
            name=kb["name"], description=kb.get("description", ""),
            vector_db_type=kb.get("vector_db_type", "chroma"),
            embed_model_id=kb.get("embed_model_id"), rerank_model_id=kb.get("rerank_model_id"),
            chunk_strategy=kb.get("chunk_strategy", "fixed"),
            chunk_size=kb.get("chunk_size", 800), overlap=kb.get("overlap", 150),
            top_k=kb.get("top_k", 5), threshold=kb.get("threshold", 0.65),
            vectorize_flow=kb.get("vectorize_flow", "precompute")
        )
        db.add(kb_obj)
    
    # 导入智能体配置
    for a in data.get("agents", []):
        existing = await db.execute(select(AgentConfig).where(AgentConfig.name == a["name"]))
        if existing.scalar_one_or_none():
            if overwrite:
                await db.execute(delete(AgentConfig).where(AgentConfig.name == a["name"]))
            else:
                continue
        agent = AgentConfig(
            name=a["name"], config_json=a["config_json"],
            is_active=a.get("is_active", True), version=1
        )
        db.add(agent)
    
    # 导入技能配置
    if HAS_SKILL and SkillConfig is not None:
        for s in data.get("skills", []):
            existing = await db.execute(select(SkillConfig).where(SkillConfig.name == s["name"]))
            if existing.scalar_one_or_none():
                if overwrite:
                    await db.execute(delete(SkillConfig).where(SkillConfig.name == s["name"]))
                else:
                    continue
            skill = SkillConfig(
                name=s["name"], description=s.get("description", ""),
                skill_type=s.get("skill_type", "python"), code=s.get("code"),
                parameters=s.get("parameters", {}), tags=s.get("tags", [])
            )
            db.add(skill)
    
    await db.commit()
    
    # 刷新技能注册中心
    if HAS_SKILL_REGISTRY and skill_registry is not None:
        await skill_registry.load_from_db()
    
    logger.info("Config import completed")

@router.get("/export")
async def export_config(db: AsyncSession = Depends(get_db)):
    data = await export_all_configs(db)
    return JSONResponse(
        content=data,
        headers={"Content-Disposition": "attachment; filename=ai_agent_config_export.json"}
    )

@router.post("/import")
async def import_config(
    file: UploadFile = File(...),
    overwrite: bool = Form(False),
    db: AsyncSession = Depends(get_db)
):
    if not file.filename.endswith('.json'):
        raise HTTPException(status_code=400, detail="只支持 JSON 文件")
    
    content = await file.read()
    try:
        data = json.loads(content)
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=400, detail=f"JSON解析失败: {str(e)}")
    
    try:
        await import_all_configs(db, data, overwrite)
        return {"code": 20001, "message": "配置导入成功", "data": {"overwrite": overwrite}}
    except Exception as e:
        await db.rollback()
        logger.error("Import failed", error=str(e))
        raise HTTPException(status_code=500, detail=f"导入失败: {str(e)}")