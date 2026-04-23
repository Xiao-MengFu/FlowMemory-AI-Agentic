# backend/services/tracing/tracer.py
import time
import json
import asyncio
from typing import Optional, Dict, Any, List
from backend.core.database import AsyncSessionLocal
from backend.models.schemas import ExecutionTrace, TokenStat
from backend.core.logger import logger
from datetime import date

class ExecutionTracer:
    """
    执行追踪器
    记录智能体每一步的输入、输出、Token 消耗和延迟
    支持异步批量写入数据库
    """
    def __init__(self, session_id: str, agent_id: int, enabled: bool = True):
        self.session_id = session_id
        self.agent_id = agent_id
        self.enabled = enabled
        self.step_index = 0
        self._buffer: List[Dict] = []
        self._lock = asyncio.Lock()

    async def start_step(self, step_type: str, input_data: Any) -> 'StepContext':
        if not self.enabled:
            return StepContext(None)
        self.step_index += 1
        return StepContext(self, self.step_index, step_type, input_data)

    async def flush(self):
        """将缓存的 Trace 写入数据库"""
        if not self._buffer:
            return
        async with self._lock:
            traces_to_save = self._buffer.copy()
            self._buffer.clear()
        try:
            async with AsyncSessionLocal() as session:
                for t_data in traces_to_save:
                    trace = ExecutionTrace(
                        session_id=self.session_id,
                        agent_id=self.agent_id,
                        step_index=t_data['step_index'],
                        step_type=t_data['step_type'],
                        input_data=t_data['input_data'],
                        output_data=t_data['output_data'],
                        token_usage=t_data['token_usage'],
                        latency_ms=t_data['latency_ms']
                    )
                    session.add(trace)
                await session.commit()
            logger.info(f"Traces flushed: {len(traces_to_save)} steps")
        except Exception as e:
            logger.error(f"Trace flush failed", error=str(e))

    async def record_step(self, step_index: int, step_type: str, input_data: Any, 
                         output_data: Any, token_usage: Dict, latency_ms: int):
        """异步记录单个步骤"""
        data = {
            'step_index': step_index,
            'step_type': step_type,
            'input_data': json.dumps(input_data) if isinstance(input_data, dict) else str(input_data)[:2000],
            'output_data': json.dumps(output_data) if isinstance(output_data, dict) else str(output_data)[:2000],
            'token_usage': token_usage,
            'latency_ms': latency_ms
        }
        async with self._lock:
            self._buffer.append(data)
            if len(self._buffer) >= 5:
                asyncio.create_task(self.flush())


class StepContext:
    """上下文管理器：自动记录步骤耗时并回调 Tracer"""
    def __init__(self, tracer: Optional[ExecutionTracer], step_index: int, 
                 step_type: str, input_data: Any):
        self.tracer = tracer
        self.step_index = step_index
        self.step_type = step_type
        self.input_data = input_data
        self.start_time = time.time() if tracer else None
        self.output_data = None
        self.token_usage = {}

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if not self.tracer:
            return
        latency_ms = int((time.time() - self.start_time) * 1000)
        output = self.output_data or ({"error": str(exc_val)} if exc_val else {})
        tokens = self.token_usage or {}
        asyncio.create_task(
            self.tracer.record_step(self.step_index, self.step_type, 
                                   self.input_data, output, tokens, latency_ms)
        )


class TokenCounter:
    """
    Token 统计器（简化版）
    基于字符估算，支持按日聚合统计
    ✅ 生产环境建议替换为 tiktoken 或模型厂商官方计数器
    """
    # 简化估算：1 token ≈ 4 字符（英文）或 1.5 字符（中文）
    AVG_CHARS_PER_TOKEN_EN = 4.0
    AVG_CHARS_PER_TOKEN_ZH = 1.5

    def __init__(self, model_name: str, agent_id: int):
        self.model_name = model_name
        self.agent_id = agent_id
        self._daily_stats: Dict[str, Dict] = {}

    def _estimate_tokens(self, text: str) -> int:
        """基于字符数估算 Token 数量"""
        if not text:
            return 0
        # 简单区分中英文比例
        zh_chars = sum(1 for c in text if '\u4e00' <= c <= '\u9fff')
        en_chars = len(text) - zh_chars
        return int(
            (zh_chars / self.AVG_CHARS_PER_TOKEN_ZH) + 
            (en_chars / self.AVG_CHARS_PER_TOKEN_EN)
        )

    async def count(self, messages: List[Dict]) -> Dict[str, int]:
        """统计一轮对话的 Token 消耗"""
        prompt_tokens = 0
        for msg in messages:
            content = msg.get("content", "")
            if isinstance(content, list):
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "text":
                        prompt_tokens += self._estimate_tokens(block.get("text", ""))
            elif isinstance(content, str):
                prompt_tokens += self._estimate_tokens(content)
        
        # 估算回复长度（实际应解析模型响应头）
        completion_tokens = prompt_tokens // 3  # 粗略估算
        
        return {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens
        }

    async def record_usage(self, token_usage: Dict[str, int]):
        """记录 Token 使用到日统计表"""
        today = date.today().isoformat()
        key = f"{self.agent_id}_{today}_{self.model_name}"
        
        async with AsyncSessionLocal() as session:
            # 尝试更新现有记录
            from sqlalchemy import select, update
            result = await session.execute(
                select(TokenStat).where(
                    TokenStat.agent_id == self.agent_id,
                    TokenStat.stat_date == today,
                    TokenStat.model_name == self.model_name
                )
            )
            existing = result.scalar_one_or_none()
            
            if existing:
                await session.execute(
                    update(TokenStat).where(TokenStat.id == existing.id).values(
                        prompt_tokens=TokenStat.prompt_tokens + token_usage.get("prompt_tokens", 0),
                        completion_tokens=TokenStat.completion_tokens + token_usage.get("completion_tokens", 0),
                        total_tokens=TokenStat.total_tokens + token_usage.get("total_tokens", 0),
                        request_count=TokenStat.request_count + 1
                    )
                )
            else:
                new_stat = TokenStat(
                    agent_id=self.agent_id,
                    stat_date=today,
                    model_name=self.model_name,
                    prompt_tokens=token_usage.get("prompt_tokens", 0),
                    completion_tokens=token_usage.get("completion_tokens", 0),
                    total_tokens=token_usage.get("total_tokens", 0),
                    request_count=1
                )
                session.add(new_stat)
            await session.commit()