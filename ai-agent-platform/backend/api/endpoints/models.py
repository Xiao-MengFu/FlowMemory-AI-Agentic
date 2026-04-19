# backend/api/endpoints/models.py
import time
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from backend.api.deps import get_db
from backend.core.logger import logger
from backend.core.config_cache import ConfigCache
from backend.models.schemas import ModelConfig, ModelType
from backend.models.pydantic_schemas import (
    ModelCreate, ModelUpdate, ModelResponse, ModelListResponse
)

router = APIRouter(prefix="/models", tags=["模型配置中心"])

@router.get("", response_model=ModelListResponse, summary="获取模型列表")
async def list_models(
    model_type: Optional[ModelType] = Query(None, description="按类型过滤"),
    db: AsyncSession = Depends(get_db)
):
    """获取模型配置列表，支持按 type 参数过滤"""
    try:
        cache = ConfigCache()
        models = await cache.list_models(model_type)
        return ModelListResponse(data=models, total=len(models))
    except Exception as e:
        logger.error("List models failed", error=str(e))
        raise HTTPException(status_code=500, detail="获取模型列表失败")

@router.get("/{model_id}", response_model=ModelResponse, summary="获取模型详情")
async def get_model(
    model_id: int,
    db: AsyncSession = Depends(get_db)
):
    """根据 ID 获取模型配置详情（缓存优先）"""
    cache = ConfigCache()
    model = await cache.get_model_by_id(model_id)
    if not model:
        raise HTTPException(status_code=404, detail_extra={"field": "model_id", "suggestion": "请检查模型 ID 是否存在"})
    return ModelResponse(data=model)

@router.post("", response_model=ModelResponse, status_code=201, summary="新增模型配置")
async def create_model(
    model_in: ModelCreate,
    db: AsyncSession = Depends(get_db)
):
    """创建新的模型配置"""
    try:
        # 检查名称唯一性
        result = await db.execute(select(ModelConfig).where(ModelConfig.name == model_in.name))
        if result.scalar_one_or_none():
            raise HTTPException(status_code=400, detail_extra={"field": "name", "suggestion": "模型名称已存在"})
        
        # 如果设为 default，先取消其他同类型的 default
        if model_in.is_default:
            await db.execute(
                update(ModelConfig)
                .where(ModelConfig.type == model_in.type, ModelConfig.is_default == True)
                .values(is_default=False)
            )
        
        # 创建新记录
        db_model = ModelConfig(
            name=model_in.name,
            type=model_in.type,
            base_url=model_in.base_url,
            api_key=model_in.api_key,
            model_name=model_in.model_name,
            hyperparams=model_in.hyperparams,
            is_default=model_in.is_default,
        )
        db.add(db_model)
        await db.commit()
        await db.refresh(db_model)
        
        # 🔄 热更新：刷新缓存
        cache = ConfigCache()
        await cache.refresh(db_model.id)
        
        logger.info("Model created", model_id=db_model.id, name=db_model.name)
        return ModelResponse(
            code=20001,
            message="配置已保存",
            data={"id": db_model.id, "name": db_model.name, "type": db_model.type.value, "is_default": db_model.is_default}
        )
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error("Create model failed", error=str(e))
        raise HTTPException(status_code=500, detail="创建模型配置失败")

@router.put("/{model_id}", response_model=ModelResponse, summary="更新模型配置（热更新）")
async def update_model(
    model_id: int,
    model_in: ModelUpdate,
    db: AsyncSession = Depends(get_db)
):
    """更新模型配置，触发缓存失效实现热更新"""
    try:
        # 检查模型是否存在
        result = await db.execute(select(ModelConfig).where(ModelConfig.id == model_id))
        db_model = result.scalar_one_or_none()
        if not db_model:
            raise HTTPException(status_code=404, detail_extra={"field": "model_id", "suggestion": "模型不存在"})
        
        # 更新字段（只更新提供的字段）
        update_data = model_in.model_dump(exclude_unset=True)
        if not update_data:
            return ModelResponse(code=20000, message="无变更", data={"id": model_id})
        
        # 如果更新 is_default，处理同类型互斥
        if "is_default" in update_data and update_data["is_default"]:
            await db.execute(
                update(ModelConfig)
                .where(ModelConfig.type == db_model.type, ModelConfig.id != model_id, ModelConfig.is_default == True)
                .values(is_default=False)
            )
        
        for key, value in update_data.items():
            setattr(db_model, key, value)
        
        await db.commit()
        await db.refresh(db_model)
        
        # 🔥 热更新核心：失效缓存，下次请求自动加载新配置
        cache = ConfigCache()
        await cache.invalidate(model_id)
        
        logger.info("Model updated (hot-reloaded)", model_id=model_id, name=db_model.name)
        return ModelResponse(
            code=20001,
            message="配置已保存，热更新生效",
            data={"id": db_model.id, "name": db_model.name, "type": db_model.type.value, "is_default": db_model.is_default, "status": "hot_reloaded"}
        )
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error("Update model failed", model_id=model_id, error=str(e))
        raise HTTPException(status_code=500, detail="更新模型配置失败")

@router.delete("/{model_id}", response_model=ModelResponse, summary="删除模型配置")
async def delete_model(
    model_id: int,
    db: AsyncSession = Depends(get_db)
):
    """删除模型配置"""
    try:
        result = await db.execute(select(ModelConfig).where(ModelConfig.id == model_id))
        db_model = result.scalar_one_or_none()
        if not db_model:
            raise HTTPException(status_code=404, detail_extra={"field": "model_id", "suggestion": "模型不存在"})
        
        model_name = db_model.name
        await db.delete(db_model)
        await db.commit()
        
        # 失效缓存
        cache = ConfigCache()
        await cache.invalidate(model_id)
        
        logger.info("Model deleted", model_id=model_id, name=model_name)
        return ModelResponse(code=20001, message="配置已删除", data={"id": model_id, "name": model_name})
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error("Delete model failed", model_id=model_id, error=str(e))
        raise HTTPException(status_code=500, detail="删除模型配置失败")