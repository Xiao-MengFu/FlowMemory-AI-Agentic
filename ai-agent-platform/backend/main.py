# backend/main.py
import os
import sys
import time
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from contextlib import asynccontextmanager

# 确保后端根目录在 Python 路径中（适配 uvicorn backend.main:app 启动方式）
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.core.logger import logger
from backend.core.database import init_db
from backend.api.endpoints.health import router as health_router
from backend.api.endpoints.models import router as models_router
from backend.api.endpoints.agents import router as agents_router
from backend.api.endpoints.chat import router as chat_router
from backend.api.endpoints.knowledge import router as knowledge_router
from backend.api.endpoints.memory import router as memory_router
from backend.api.endpoints.tracing import router as tracing_router
from backend.api.endpoints.stats import router as stats_router
from backend.api.endpoints.realtime import router as realtime_router
from backend.api.endpoints.workflow import router as workflow_router
from backend.api.endpoints.pipeline import router as pipeline_router
from backend.api.endpoints.plan import router as plan_router 
from backend.api.endpoints.skills import router as skills_router
from backend.api.endpoints.export_import import router as export_import_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理：启动时初始化 DB，关闭时清理资源"""
    logger.info("🚀 Starting AI Agent Platform v5.0...")
    await init_db()
    logger.info("✅ Database & Core modules initialized.")
    yield
    logger.info("🛑 Shutting down AI Agent Platform...")

app = FastAPI(
    title="AI Agent Platform",
    description="高度可配置的 AI Agent 可视化搭建平台 (基于 AgentScope)",
    version="5.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境请替换为前端具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    # 兼容 FastAPI 原生 dict detail 传递
    detail_payload = exc.detail if isinstance(exc.detail, dict) else {}
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": exc.status_code,
            "message": exc.detail if isinstance(exc.detail, str) else detail_payload.get("suggestion", "请求失败"),
            "detail": detail_payload,
            "timestamp": time.time()
        }
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """统一处理参数校验错误，确保可序列化"""
    # 安全序列化错误详情：过滤 bytes 类型
    def safe_serialize(obj):
        if isinstance(obj, bytes):
            return obj.decode("utf-8", errors="replace")
        elif isinstance(obj, dict):
            return {k: safe_serialize(v) for k, v in obj.items()}
        elif isinstance(obj, (list, tuple)):
            return [safe_serialize(item) for item in obj]
        elif hasattr(obj, "__dict__"):
            return safe_serialize(obj.__dict__)
        else:
            return obj
    
    return JSONResponse(
        status_code=422,
        content={
            "code": 42200,
            "message": "参数校验失败",
            "detail": safe_serialize(exc.errors()),
            "timestamp": time.time()
        }
    )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception", error=str(exc), exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "code": 50000,
            "message": "服务器内部错误",
            "detail": "请联系管理员或查看服务端日志",
            "timestamp": time.time()
        }
    )

# 📌 注册路由
app.include_router(health_router, prefix="/api", tags=["运维监控"])
app.include_router(models_router, prefix="/api", tags=["模型配置中心"])
app.include_router(agents_router, prefix="/api", tags=["智能体配置中心"])
app.include_router(chat_router, prefix="/api", tags=["对话交互"])
app.include_router(knowledge_router, prefix="/api", tags=["RAG 知识库"])
app.include_router(memory_router, prefix="/api", tags=["记忆系统"])
app.include_router(tracing_router, prefix="/api", tags=["执行追踪"])
app.include_router(stats_router, prefix="/api", tags=["Token 统计"])
app.include_router(realtime_router, prefix="/api", tags=["实时智能体"])
app.include_router(workflow_router, prefix="/api", tags=["多智能体协同"])
app.include_router(pipeline_router, prefix="/api", tags=["高级工作流"])
app.include_router(plan_router, prefix="/api", tags=["自主任务规划"])
app.include_router(skills_router, prefix="/api", tags=["技能管理"])
app.include_router(export_import_router, prefix="/api", tags=["配置导入导出"])

@app.get("/", tags=["Root"])
async def root():
    return {
        "message": "AI Agent Platform API is running.",
        "docs": "/docs",
        "health": "/api/health"
    }