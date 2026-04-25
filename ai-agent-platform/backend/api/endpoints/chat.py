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
    kb_id: Optional[int] = Form(None, description="知识库 ID"),
    memory_strategy: str = Form("ring_buffer", description="记忆策略"),
    enable_tracing: bool = Form(False, description="是否开启执行追踪"),
    db: AsyncSession = Depends(get_db)
):
    try:
        result = await db.execute(select(AgentConfig).where(AgentConfig.id == agent_id))
        agent = result.scalar_one_or_none()
        if not agent:
            raise HTTPException(status_code=404, detail={"field": "agent_id", "suggestion": "智能体不存在"})

        config = agent.config_json
        sys_prompt = config.get("sys_prompt", "You are a helpful assistant.")
        tool_names = config.get("tool_names", [])

        content_blocks = await MultimodalProcessor.process_uploads(files, message)
        user_text = message or " ".join([b.get("text", "") for b in content_blocks if b.get("type") == "text"])

        rag_context = ""
        kb_results = []   # 存储检索到的文档片段（用于引用）
        if kb_id:
            kb_res = await db.execute(select(KBModel).where(KBModel.id == kb_id))
            kb_cfg = kb_res.scalar_one_or_none()
            if kb_cfg:
                kb_results = await RAGService.search(
                    kb_id=str(kb_cfg.id), query=user_text, top_k=kb_cfg.top_k, 
                    threshold=kb_cfg.threshold, rerank_model_id=kb_cfg.rerank_model_id, enable_rerank=True
                )
                if kb_results:
                    citations = [f"[{i+1}] {r['content']}" for i, r in enumerate(kb_results)]
                    rag_context = "【知识库参考】\n" + "\n".join(citations) + "\n\n请基于资料回答，并在句末标注引用。"

        session_id = str(uuid.uuid4())[:8]
        engine = AgentEngine(agent_id=agent_id, session_id=session_id)
        await engine.build_agent(
            agent_config=config, sys_prompt=sys_prompt, tool_names=tool_names,
            memory_strategy=memory_strategy, enable_tracing=enable_tracing
        )

        async def event_generator():
            yield f"data: {json.dumps({'type': 'session_start', 'session_id': session_id}, ensure_ascii=False)}\n\n"
            try:
                result_data = await engine.run(user_msg=user_text, kb_context=rag_context)
                response_text = result_data.get("response", "")
                
                # 流式输出 token
                for i in range(0, len(response_text), 12):
                    chunk = response_text[i:i+12]
                    yield f"data: {json.dumps({'type': 'token', 'content': chunk}, ensure_ascii=False)}\n\n"
                
                # 发送引用列表（citations）
                if kb_results:
                    citations_data = [
                        {"index": i+1, "content": r["content"], "source": r.get("source", "unknown")}
                        for i, r in enumerate(kb_results)
                    ]
                    yield f"data: {json.dumps({'type': 'citations', 'citations': citations_data}, ensure_ascii=False)}\n\n"
                
                if enable_tracing:
                    yield f"data: {json.dumps({'type': 'trace_ready', 'session_id': session_id}, ensure_ascii=False)}\n\n"
                    
                yield f"data: {json.dumps({'type': 'done', 'token_usage': result_data.get('token_usage')}, ensure_ascii=False)}\n\n"
            except Exception as e:
                logger.error("Agent execution failed", error=str(e), traceback=traceback.format_exc())
                yield f"data: {json.dumps({'type': 'error', 'message': f'执行异常: {str(e)}'}, ensure_ascii=False)}\n\n"

        return StreamingResponse(
            event_generator(), media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"}
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Chat init failed", error=str(e))
        raise HTTPException(status_code=500, detail={"field": "chat", "suggestion": "请求初始化失败"})