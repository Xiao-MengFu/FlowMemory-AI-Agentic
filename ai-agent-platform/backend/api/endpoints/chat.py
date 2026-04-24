# backend/api/endpoints/chat.py
import json
import uuid
import traceback
from typing import List, Optional
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.api.deps import get_db
from backend.core.logger import logger
from backend.models.schemas import AgentConfig, KnowledgeBase as KBModel
from backend.services.multimodal_processor import MultimodalProcessor
from backend.services.agent_engine import AgentEngine
from backend.services.rag_service import RAGService

router = APIRouter(prefix="/chat", tags=["对话交互"])

@router.post("", summary="流式 ReAct 智能体对话接口 (SSE)")
async def stream_chat(
    agent_id: int = Form(..., description="智能体 ID"),
    message: str = Form("", description="用户文本输入"),
    files: List[UploadFile] = File(default=[], description="多模态附件"),
    kb_id: Optional[int] = Form(None, description="知识库 ID (用于 RAG 检索)"),
    memory_strategy: str = Form("ring_buffer", description="记忆策略"),
    ring_buffer_size: int = Form(5, description="环形缓冲窗口大小"),
    enable_tracing: bool = Form(False, description="是否开启执行追踪"),
    db: AsyncSession = Depends(get_db)
):
    """
    接收表单/文件，构建多模态消息，注入 RAG 上下文与记忆策略，
    通过 AgentScope ReActAgent 推理，并严格遵循 text/event-stream 协议流式返回
    """
    try:
        # 1. 获取智能体配置
        result = await db.execute(select(AgentConfig).where(AgentConfig.id == agent_id))
        agent = result.scalar_one_or_none()
        if not agent:
            raise HTTPException(status_code=404, detail={"field": "agent_id", "suggestion": "智能体不存在"})

        config = agent.config_json
        sys_prompt = config.get("sys_prompt", "You are a helpful assistant.")
        tool_names = config.get("tool_names", [])

        # 2. 处理多模态输入 -> 构建 content blocks
        content_blocks = await MultimodalProcessor.process_uploads(files, message)
        # 提取纯文本用于 RAG 检索与记忆系统
        user_text = message or " ".join([b.get("text", "") for b in content_blocks if b.get("type") == "text"])

        # 3. RAG 上下文注入 (可选)
        rag_context = ""
        if kb_id:
            kb_result = await db.execute(select(KBModel).where(KBModel.id == kb_id))
            kb_cfg = kb_result.scalar_one_or_none()
            if kb_cfg:
                kb_results = await RAGService.search(
                    kb_id=str(kb_cfg.id),
                    query=user_text,
                    top_k=kb_cfg.top_k,
                    threshold=kb_cfg.threshold,
                    rerank_model_id=kb_cfg.rerank_model_id,
                    enable_rerank=True
                )
                if kb_results:
                    citations = [f"[{i+1}] {r['content']}" for i, r in enumerate(kb_results)]
                    rag_context = "【知识库参考】\n" + "\n".join(citations) + "\n\n请基于以上资料回答，并在句末标注引用如 [1]。"

        # 4. 初始化 AgentEngine & 构建智能体
        session_id = str(uuid.uuid4())[:8]
        engine = AgentEngine(agent_id=agent_id, session_id=session_id)

        # 构建带记忆策略与工具链的 ReAct 智能体
        await engine.build_agent(
            agent_config=config,
            sys_prompt=sys_prompt,
            tool_names=tool_names,
            memory_strategy=memory_strategy,
            enable_tracing=enable_tracing,
            history=[]  # AgentScope ReAct 内部已维护 WorkingMemory，此处可后续接入 LongTerm
        )

        # 5. 定义 SSE 流生成器
        async def event_generator():
            yield f" {json.dumps({'type': 'session_start', 'session_id': session_id}, ensure_ascii=False)}\n\n"
            try:
                # 调用 AgentEngine 执行推理
                result = await engine.run(user_msg=user_text, files=None, kb_context=rag_context)
                response_text = result.get("response", "")

                # AgentScope v1.0 ReAct 默认阻塞，此处将完整响应按段落拆分模拟流式推送
                # 实际生产可替换为真正的 stream=True 逐 Token 推送
                chunks = [response_text[i:i+15] for i in range(0, len(response_text), 15)]
                for chunk in chunks:
                    yield f" {json.dumps({'type': 'token', 'content': chunk}, ensure_ascii=False)}\n\n"

                # 附加 RAG 引用标记（前端可据此高亮溯源）
                if rag_context:
                    yield f"data: {json.dumps({'type': 'citation', 'data': {'kb_id': kb_id}}, ensure_ascii=False)}\n\n"

                yield f" {json.dumps({'type': 'session_end', 'finish_reason': 'stop', 'trace_enabled': enable_tracing}, ensure_ascii=False)}\n\n"

            except Exception as e:
                logger.error("Agent execution failed", error=str(e), traceback=traceback.format_exc())
                yield f"data: {json.dumps({'type': 'error', 'message': f'智能体执行异常: {str(e)}'}, ensure_ascii=False)}\n\n"
            finally:
                yield f"data: {json.dumps({'type': 'done'}, ensure_ascii=False)}\n\n"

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