# backend/core/config_cache.py
import asyncio
from typing import Dict, Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.models.schemas import ModelConfig, ModelType
from backend.core.database import engine
from backend.core.logger import logger

class ConfigCache:
    """
    模型配置内存缓存 + 热更新机制
    单例模式，支持手动 invalidate 触发缓存失效
    """
    _instance: Optional["ConfigCache"] = None
    _lock: asyncio.Lock = asyncio.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._cache: Dict[int, Dict] = {}
            cls._instance._cache_by_name: Dict[str, Dict] = {}
        return cls._instance

    async def get_model_by_id(self, model_id: int) -> Optional[Dict]:
        """根据 ID 获取模型配置（缓存优先）"""
        if model_id in self._cache:
            logger.debug("Cache hit", model_id=model_id)
            return self._cache[model_id].copy()
        
        async with self._lock:
            # 双重检查锁
            if model_id in self._cache:
                return self._cache[model_id].copy()
            
            async with AsyncSession(engine) as session:
                result = await session.execute(
                    select(ModelConfig).where(ModelConfig.id == model_id)
                )
                obj = result.scalar_one_or_none()
                if obj:
                    data = {
                        "id": obj.id,
                        "name": obj.name,
                        "type": obj.type.value,
                        "base_url": obj.base_url,
                        "api_key": obj.api_key,
                        "model_name": obj.model_name,
                        "hyperparams": obj.hyperparams,
                        "is_default": obj.is_default,
                    }
                    self._cache[model_id] = data
                    self._cache_by_name[obj.name] = data
                    logger.info("Cache loaded", model_id=model_id, name=obj.name)
                    return data.copy()
        return None

    async def get_model_by_name(self, name: str) -> Optional[Dict]:
        """根据名称获取模型配置"""
        if name in self._cache_by_name:
            return self._cache_by_name[name].copy()
        
        async with self._lock:
            if name in self._cache_by_name:
                return self._cache_by_name[name].copy()
            
            async with AsyncSession(engine) as session:
                result = await session.execute(
                    select(ModelConfig).where(ModelConfig.name == name)
                )
                obj = result.scalar_one_or_none()
                if obj:
                    data = {
                        "id": obj.id,
                        "name": obj.name,
                        "type": obj.type.value,
                        "base_url": obj.base_url,
                        "api_key": obj.api_key,
                        "model_name": obj.model_name,
                        "hyperparams": obj.hyperparams,
                        "is_default": obj.is_default,
                    }
                    self._cache[obj.id] = data
                    self._cache_by_name[name] = data
                    return data.copy()
        return None

    async def list_models(self, model_type: Optional[ModelType] = None) -> List[Dict]:
        """列出模型（支持按类型过滤）"""
        async with AsyncSession(engine) as session:
            query = select(ModelConfig)
            if model_type:
                query = query.where(ModelConfig.type == model_type)
            result = await session.execute(query)
            objs = result.scalars().all()
            return [
                {
                    "id": obj.id,
                    "name": obj.name,
                    "type": obj.type.value,
                    "is_default": obj.is_default,
                }
                for obj in objs
            ]

    async def invalidate(self, model_id: int):
        """手动失效单个模型缓存（热更新触发点）"""
        async with self._lock:
            if model_id in self._cache:
                name = self._cache[model_id].get("name")
                del self._cache[model_id]
                if name and name in self._cache_by_name:
                    del self._cache_by_name[name]
                logger.info("Cache invalidated", model_id=model_id)

    async def invalidate_all(self):
        """失效全部缓存（慎用）"""
        async with self._lock:
            self._cache.clear()
            self._cache_by_name.clear()
            logger.warning("All model cache invalidated")

    async def refresh(self, model_id: int):
        """强制从数据库刷新单个模型缓存"""
        await self.invalidate(model_id)
        await self.get_model_by_id(model_id)