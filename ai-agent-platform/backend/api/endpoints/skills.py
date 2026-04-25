# backend/api/endpoints/skills.py
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from pydantic import BaseModel, Field
from backend.api.deps import get_db
from backend.core.logger import logger
from backend.models.schemas import SkillConfig
from backend.models.pydantic_schemas import ModelResponse, ModelListResponse
from backend.services.skill_registry import skill_registry

router = APIRouter(prefix="/skills", tags=["技能管理"])

class SkillCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: str = Field("", max_length=500)
    skill_type: str = Field("python", pattern="^(builtin|python|shell)$")
    code: Optional[str] = None
    parameters: Optional[dict] = {}
    tags: Optional[List[str]] = []

class SkillUpdate(BaseModel):
    description: Optional[str] = None
    code: Optional[str] = None
    parameters: Optional[dict] = None
    tags: Optional[List[str]] = None

@router.get("", response_model=ModelListResponse, summary="获取技能列表")
async def list_skills(
    skill_type: Optional[str] = Query(None, description="filter by type"),
    db: AsyncSession = Depends(get_db)
):
    try:
        # 从数据库查询
        query = select(SkillConfig)
        if skill_type:
            query = query.where(SkillConfig.skill_type == skill_type)
        result = await db.execute(query)
        skills = result.scalars().all()
        data = [{"id": s.id, "name": s.name, "description": s.description, "skill_type": s.skill_type, "tags": s.tags} for s in skills]
        return ModelListResponse(data=data, total=len(data))
    except Exception as e:
        logger.error("List skills failed", error=str(e))
        raise HTTPException(status_code=500, detail="获取技能列表失败")

@router.post("", response_model=ModelResponse, status_code=201, summary="创建技能")
async def create_skill(skill_in: SkillCreate, db: AsyncSession = Depends(get_db)):
    try:
        # 检查重名
        result = await db.execute(select(SkillConfig).where(SkillConfig.name == skill_in.name))
        if result.scalar_one_or_none():
            raise HTTPException(status_code=400, detail={"field": "name", "suggestion": "技能名称已存在"})
        db_skill = SkillConfig(
            name=skill_in.name,
            description=skill_in.description,
            skill_type=skill_in.skill_type,
            code=skill_in.code,
            parameters=skill_in.parameters,
            tags=skill_in.tags or []
        )
        db.add(db_skill)
        await db.commit()
        await db.refresh(db_skill)
        # 重新加载到注册中心
        await skill_registry.load_from_db()
        logger.info("Skill created", skill_id=db_skill.id, name=db_skill.name)
        return ModelResponse(code=20001, message="技能创建成功", data={"id": db_skill.id, "name": db_skill.name})
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error("Create skill failed", error=str(e))
        raise HTTPException(status_code=500, detail="创建技能失败")

@router.get("/{skill_id}", response_model=ModelResponse, summary="获取技能详情")
async def get_skill(skill_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(SkillConfig).where(SkillConfig.id == skill_id))
    skill = result.scalar_one_or_none()
    if not skill:
        raise HTTPException(status_code=404, detail={"field": "skill_id", "suggestion": "技能不存在"})
    return ModelResponse(data={"id": skill.id, "name": skill.name, "description": skill.description, "skill_type": skill.skill_type, "code": skill.code, "parameters": skill.parameters, "tags": skill.tags})

@router.put("/{skill_id}", response_model=ModelResponse, summary="更新技能")
async def update_skill(skill_id: int, skill_in: SkillUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(SkillConfig).where(SkillConfig.id == skill_id))
    skill = result.scalar_one_or_none()
    if not skill:
        raise HTTPException(status_code=404, detail={"field": "skill_id", "suggestion": "技能不存在"})
    update_data = skill_in.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(skill, key, value)
    await db.commit()
    await skill_registry.load_from_db()
    return ModelResponse(code=20001, message="技能已更新", data={"id": skill.id, "name": skill.name})

@router.delete("/{skill_id}", response_model=ModelResponse, summary="删除技能")
async def delete_skill(skill_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(SkillConfig).where(SkillConfig.id == skill_id))
    skill = result.scalar_one_or_none()
    if not skill:
        raise HTTPException(status_code=404, detail={"field": "skill_id", "suggestion": "技能不存在"})
    await db.delete(skill)
    await db.commit()
    await skill_registry.load_from_db()
    return ModelResponse(code=20001, message="技能已删除", data={"id": skill_id, "name": skill.name})