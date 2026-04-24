# backend/services/agent_engine.py
import uuid
import json
import time
from typing import Dict, List, Optional, Any, AsyncGenerator
from agentscope.agent import ReActAgent
from agentscope.message import Msg
from agentscope.tool import Toolkit
from backend.core.logger import logger
from backend.core.config_cache import ConfigCache
from backend.services.tool_registry import tool_registry
from backend.models.schemas import ModelType, MemoryStrategy
from backend.services.memory.base import MemoryFactory, BaseMemoryAdapter
from backend.services.tracing.tracer import ExecutionTracer, StepContext, TokenCounter

class AgentEngine:
    """AgentScope 引擎封装层：支持流式、多策略记忆、动态工具与全链路追踪"""

    def __init__(self, agent_id: int, session_id: str = None):
        self.agent_id = agent_id
        self.session_id = session_id or str(uuid.uuid4())[:8]
        self._agent: Optional[ReActAgent] = None
        self._config_cache = ConfigCache()
        self._tracer: Optional[ExecutionTracer] = None
        self._memory: Optional[BaseMemoryAdapter] = None
        self._token_counter: Optional[TokenCounter] = None

    async def build_agent(
        self,
        agent_config: Dict[str, Any],
        sys_prompt: str,
        tool_names: List[str] = None,
        mcp_servers: List[Dict] = None,
        memory_strategy: str = MemoryStrategy.RING_BUFFER.value,
        enable_tracing: bool = False,
        history: List[Dict] = None
    ) -> ReActAgent:
        """构建智能体实例"""
        # 1. 初始化追踪器
        self._tracer = ExecutionTracer(session_id=self.session_id, agent_id=self.agent_id, enabled=enable_tracing)

        # 2. 动态加载记忆策略
        try:
            strategy_config = {
                "window_size": 5,
                "embed_model_id": agent_config.get("embed_model_id"),
                "llm_model_id": agent_config.get("model_id"),
                "retrieval_threshold": 0.65
            }
            self._memory = MemoryFactory.create(strategy=memory_strategy, config=strategy_config)
        except Exception as e:
            logger.error(f"Memory init failed, fallback to RingBuffer", error=str(e))
            self._memory = MemoryFactory.create(MemoryStrategy.RING_BUFFER.value, {"window_size": 5})

        # 3. 加载模型配置
        model_id = agent_config.get("model_id")
        if not model_id: raise ValueError("model_id is required")
        model_cfg = await self._config_cache.get_model_by_id(model_id)
        if not model_cfg: raise ValueError(f"Model config not found: {model_id}")

        # 4. 初始化 Token 计数器
        if enable_tracing:
            self._token_counter = TokenCounter(model_name=model_cfg["model_name"], agent_id=self.agent_id)

        # 5. 准备 AgentScope 模型配置
        as_model_config = {
            "config_name": model_cfg["name"],
            "model_type": "openai_chat",
            "model_name": model_cfg["model_name"],
            "api_key": model_cfg["api_key"],
            "base_url": model_cfg["base_url"].rstrip("/"),
            "stream": True, # 🔥 开启底层模型的流式支持
            **model_cfg.get("hyperparams", {})
        }

        # 6. 注册工具
        toolkit = Toolkit()
        if tool_names:
            for tool_name in tool_names:
                tool_meta = tool_registry.get_tool(tool_name)
                if tool_meta:
                    # AgentScope 需要标准的 Tool 包装
                    from backend.services.tool_registry import tool_registry as TR
                    # 这里需要适配为 AgentScope 的 Tool 格式，或者直接使用 toolkit.register_tool_function
                    toolkit.register_tool_function(
                        TR._functions[tool_name], # 直接取函数对象
                        name=tool_name,
                        description=tool_meta["description"],
                        parameters=tool_meta["parameters"]
                    )

        # 7. 构建 AgentScope ReAct 智能体
        self._agent = ReActAgent(
            name=agent_config.get("name", "Agent"),
            sys_prompt=sys_prompt,
            model_config=as_model_config,
            toolkit=toolkit if toolkit.tools else None,
            memory=True,
            max_retries=2
        )

        logger.info(f"Agent built: id={self.agent_id}, memory={memory_strategy}")
        return self._agent

    async def run(self, user_msg: str, files: List[str] = None, kb_context: str = None) -> Dict[str, Any]:
        """执行推理并返回结果"""
        if not self._agent: raise RuntimeError("Agent not built")

        content = user_msg
        if kb_context:
            content = f"{kb_context}\n\nUser: {user_msg}"

        try:
            # 1. 获取带记忆增强的上下文
            # 注意：这里我们简化处理，将 history 传入 memory adapter
            # 实际 ReActAgent 内部管理 memory，这里用于注入额外上下文
            history = self._agent.memory.get_memory() if hasattr(self._agent, 'memory') else []
            
            # 获取增强后的消息列表
            enhanced_msgs = await self._memory.get_context(self.agent_id, query=user_msg, history=history)
            
            # 2. 注入知识库增强
            for msg in enhanced_msgs:
                if msg.get("role") == "system" and kb_context:
                    msg["content"] += f"\n{kb_context}"

            # 3. 构造用户消息
            user_content = [{"type": "text", "text": content}]
            user_msg_obj = Msg(name="user", content=user_content, role="user")

            # 4. 记录开始
            start_time = time.time()
            if self._token_counter:
                input_tokens = await self._token_counter.count([{"role": "user", "content": content}])
            else:
                input_tokens = {"total_tokens": 0}

            # 5. 调用 AgentScope 回复 (ReAct 循环内部处理流式，对外阻塞返回完整 Msg)
            # 为了实现前端流式体验，我们记录工具调用步骤，并在最后流式输出文本
            with StepContext(self._tracer, self._tracer.step_index + 1, "react_execution", {"input": user_msg}) as ctx:
                response = await self._agent(user_msg_obj)
                
                # 提取回复内容
                res_content = response.content
                if isinstance(res_content, list):
                    # 提取第一个文本块
                    text_blocks = [b for b in res_content if isinstance(b, dict) and b.get("type") == "text"]
                    res_content = text_blocks[0].get("text", "") if text_blocks else str(res_content)
                
                duration = int((time.time() - start_time) * 1000)
                
                # Token 统计
                if self._token_counter:
                    output_tokens = await self._token_counter.count([{"role": "assistant", "content": res_content}])
                    total_usage = {
                        "prompt_tokens": input_tokens.get("total_tokens", 0),
                        "completion_tokens": output_tokens.get("total_tokens", 0),
                        "total_tokens": input_tokens.get("total_tokens", 0) + output_tokens.get("total_tokens", 0)
                    }
                    await self._token_counter.record_usage(total_usage)
                else:
                    total_usage = {"total_tokens": 0}

                ctx.token_usage = total_usage
                ctx.output_data = {"output_len": len(res_content), "latency": duration}

                # 6. 存储记忆
                if self._memory:
                    await self._memory.store_fragment(self.agent_id, content, {"type": "user_query", "is_important": False})
                    if len(res_content) > 20:
                        await self._memory.store_fragment(self.agent_id, res_content, {"type": "assistant_reply", "is_important": True})

                # 7. 刷盘 Trace
                if self._tracer.enabled:
                    await self._tracer.flush()

                return {
                    "response": res_content,
                    "session_id": self.session_id,
                    "token_usage": total_usage,
                    "trace_enabled": self._tracer.enabled
                }

        except Exception as e:
            logger.error(f"Agent run failed", error=str(e))
            if self._tracer: await self._tracer.flush()
            raise