# backend/api/endpoints/health.py
import os
import time
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from backend.api.deps import get_db
from backend.core.logger import logger

router = APIRouter(tags=["运维监控"])

@router.get("/health", summary="服务健康检查")
async def health_check(db: AsyncSession = Depends(get_db)):
    """
    返回服务状态、数据库连接、模块开关状态及基础资源信息。
    对应计划书 12.5 健康检查增强
    """
    # 1. 数据库连接测试
    try:
        await db.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as e:
        logger.error("Health check: DB connection failed", error=str(e))
        db_status = "disconnected"

    # 2. 模块状态 (读取环境变量)
    modules = {
        "memory": {
            "enabled": True,
            "strategy": os.getenv("MEMORY_DEFAULT_STRATEGY", "ring_buffer"),
            "persist_ok": True  # 后续接入持久化逻辑后动态计算
        },
        "tracing": {
            "enabled": os.getenv("ENABLE_TRACE_DEFAULT", "false").lower() == "true",
            "trace_count_24h": 0
        },
        "realtime": {
            "enabled": os.getenv("REALTIME_ENABLED", "false").lower() == "true",
            "active_connections": 0
        }
    }

    response = {
        "status": "ok" if db_status == "connected" else "degraded",
        "version": "5.0",
        "database": db_status,
        "modules": modules,
        "resources": {
            "sqlite_size_mb": 0.0,
            "memory_usage_mb": 0.0
        },
        "timestamp": time.time()
    }
    return response