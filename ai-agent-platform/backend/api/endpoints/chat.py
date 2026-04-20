# backend/api/endpoints/chat.py
import uuid
import json
import time
from typing import Optional, List
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from backend.api.deps import get_db
from backend.core.logger import logger
from backend.services.multimodal_processor import MultimodalProcessor
from backend.services.vlm_service import VLMService
from backend.models.schemas import AgentConfig
from sqlalchemy import select

router = APIRouter(prefix="/chat", tags=["对话交互"])

@router.post("", summary="流式多模态对话接口")
async def stream_chat(
    agent_id: int = Form(..., description="智能体 ID"),
    message: str = Form("", description="用户文本输入"),
    files: List[UploadFile] = File(default=[], description="多模态附件"),
    db: AsyncSession = Depends(get_db)
):
    """
    接收表单/文件上传，构建 AgentScope 多模态消息，流式返回 VLM 响应
    """
    try:
        # 1. 获取智能体配置
        result = await db.execute(select(AgentConfig).where(AgentConfig.id == agent_id))
        agent = result.scalar_one_or_none()
        if not agent:
            raise HTTPException(status_code=404, detail="智能体不存在")
        
        config = agent.config_json
        model_id = config.get("model_id")
        sys_prompt = config.get("sys_prompt", "You are a helpful assistant.")
        
        if not model_id:
            raise HTTPException(status_code=400, detail="智能体未配置模型 ID")

        # 2. 处理多模态输入 -> AgentScope content blocks
        content_blocks = await MultimodalProcessor.process_uploads(files, message)
        
        # 3. 构建消息历史（AgentScope 格式）[[20]]
        # ✅ 注意：AgentScope 的 messages 是 list[dict]，每个 dict 有 role 和 content
        messages = [
            {"role": "system", "content": [{"type": "text", "text": sys_prompt}]},
            {"role": "user", "content": content_blocks}  # content_blocks 已是 [{"type": "...", ...}] 格式
        ]

        # 4. 定义 SSE 流生成器
        async def event_generator():
            session_id = str(uuid.uuid4())[:8]
            yield f"data: {json.dumps({'type': 'session_start', 'session_id': session_id})}\n\n"
            
            async for token in VLMService.chat_completion(model_id=model_id, messages=messages, stream=True):
                yield f"data: {json.dumps({'type': 'token', 'content': token})}\n\n"
            
            yield f"data: {json.dumps({'type': 'session_end', 'finish_reason': 'stop'})}\n\n"
            yield "data: [DONE]\n\n"

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no"
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Chat stream failed", agent_id=agent_id, error=str(e))
        raise HTTPException(status_code=500, detail="对话流生成失败")