# backend/api/endpoints/chat.py
import os
import uuid
import json
import traceback
from typing import List
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from backend.api.deps import get_db
from backend.core.logger import logger
from backend.services.multimodal_processor import MultimodalProcessor
from backend.services.vlm_service import VLMService
from backend.models.schemas import AgentConfig
from backend.services.memory.ring_buffer import RingBufferMemory
# from backend.services.tracing.tracer import ExecutionTracer, TokenCounter
from backend.services.tracing.tracer import ExecutionTracer
from sqlalchemy import select

router = APIRouter(prefix="/chat", tags=["对话交互"])

@router.post("", summary="流式多模态对话接口 (SSE)")
async def stream_chat(
    agent_id: int = Form(..., description="智能体 ID"),
    message: str = Form("", description="用户文本输入"),
    files: List[UploadFile] = File(default=[], description="多模态附件"),
    db: AsyncSession = Depends(get_db)
):
    """
    接收表单/文件上传，构建多模态消息，通过 SSE 流式返回 VLM 响应
    严格遵循 text/event-stream 协议规范 (RFC 6640 兼容)
    """
    try:
        # 1. 获取智能体配置
        result = await db.execute(select(AgentConfig).where(AgentConfig.id == agent_id))
        agent = result.scalar_one_or_none()
        if not agent:
            raise HTTPException(status_code=404, detail={"field": "agent_id", "suggestion": "智能体不存在"})
        
        config = agent.config_json
        model_id = config.get("model_id")
        sys_prompt = config.get("sys_prompt", "You are a helpful assistant.")
        
        if not model_id:
            raise HTTPException(status_code=400, detail={"field": "config", "suggestion": "智能体未配置模型 ID"})

        # 2. 处理多模态输入 -> 构建 content blocks
        content_blocks = await MultimodalProcessor.process_uploads(files, message)
        
        # 3. 构建 AgentScope 兼容的消息结构
        messages = [
            {"role": "system", "content": [{"type": "text", "text": sys_prompt}]},
            {"role": "user", "content": content_blocks}
        ]

        # 4. 定义 SSE 流生成器
        async def event_generator():
            session_id = str(uuid.uuid4())[:8]
            try:
                # ✅ 修复：会话开始信号补全 data: 前缀
                yield f"data: {json.dumps({'type': 'session_start', 'session_id': session_id}, ensure_ascii=False)}\n\n"
                
                # 流式 Token 推送
                async for token in VLMService.chat_completion(model_id=model_id, messages=messages, stream=True):
                    yield f"data: {json.dumps({'type': 'token', 'content': token}, ensure_ascii=False)}\n\n"
                
                # ✅ 修复：会话结束信号补全 data: 前缀
                yield f"data: {json.dumps({'type': 'session_end', 'finish_reason': 'stop'}, ensure_ascii=False)}\n\n"
                
            except Exception as e:
                logger.error("SSE stream generation failed", agent_id=agent_id, error=str(e), traceback=traceback.format_exc())
                # 主动推送错误事件，防止前端永久挂起
                yield f"data: {json.dumps({'type': 'error', 'message': f'模型调用异常: {str(e)}'}, ensure_ascii=False)}\n\n"
            finally:
                yield f"data: {json.dumps({'type': 'done'})}\n\n"

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no"  # 禁用 Nginx 缓冲
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Chat request initialization failed", agent_id=agent_id, error=str(e))
        raise HTTPException(status_code=500, detail={"field": "chat", "suggestion": "对话请求初始化失败"})