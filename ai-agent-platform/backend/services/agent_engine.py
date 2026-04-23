# backend/services/agent_engine.py
import uuid
import json
import time
from typing import Dict, List, Optional, Any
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
    """
    AgentScope 引擎封装层
    集成：模型加载、工具注册、记忆管理、执行追踪、Token 统计
    """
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
        self._tracer = ExecutionTracer(
            session_id=self.session_id, 
            agent_id=self.agent_id, 
            enabled=enable_tracing
        )

        # 2. 初始化记忆适配器
        try:
            self._memory = MemoryFactory.create(strategy=memory_strategy, config={'window_size': 5})
        except Exception as e:
            logger.error(f"Memory init failed, fallback to default", error=str(e))
            self._memory = MemoryFactory.create(MemoryStrategy.RING_BUFFER.value, {'window_size': 5})

        # 3. 加载模型配置
        model_id = agent_config.get("model_id")
        if not model_id: raise ValueError("model_id is required")
        model_cfg = await self._config_cache.get_model_by_id(model_id)
        if not model_cfg: raise ValueError(f"Model config not found: {model_id}")

        # 4. 初始化 Token 计数器 (如果开启追踪)
        if enable_tracing:
            self._token_counter = TokenCounter(
                model_name=model_cfg["model_name"], 
                agent_id=self.agent_id
            )

        as_model_config = {
            "config_name": model_cfg["name"],
            "model_type": "openai_chat",
            "model_name": model_cfg["model_name"],
            "api_key": model_cfg["api_key"],
            "base_url": model_cfg["base_url"].rstrip("/"),
            **model_cfg.get("hyperparams", {})
        }

        # 5. 注册工具
        toolkit = Toolkit()
        if tool_names:
            for tool_name in tool_names:
                tool_meta = tool_registry.get_tool(tool_name)
                if tool_meta:
                    async def wrapper(**kwargs):
                        return await tool_registry.execute(tool_name, **kwargs)
                    toolkit.register_tool_function(
                        wrapper, name=tool_name, 
                        description=tool_meta["description"], 
                        parameters=tool_meta["parameters"]
                    )

        # 6. 构建 Agent
        self._agent = ReActAgent(
            name=agent_config.get("name", "Agent"),
            sys_prompt=sys_prompt,
            model_config=as_model_config,
            toolkit=toolkit if toolkit.tools else None,
            memory=True,
            max_retries=3
        )

        # 7. 注入外部记忆上下文
        if history and self._memory:
            with StepContext(self._tracer, 0, "memory_retrieval", {"history_len": len(history)}) as ctx:
                context_msgs = await self._memory.get_context(self.agent_id, history=history)
                if context_msgs:
                    memory_summary = "\n".join([f"- {m['role']}: {m['content'][:50]}..." for m in context_msgs])
                    self._agent.sys_prompt += f"\n\n【历史记忆上下文】\n{memory_summary}"
                ctx.output_data = {"context_size": len(context_msgs)}

        logger.info(f"Agent built: id={self.agent_id}, session={self.session_id}")
        return self._agent

    async def run(self, user_msg: str, files: List[str] = None, kb_context: str = None) -> Dict[str, Any]:
        """执行推理并记录 Trace + Token"""
        if not self._agent: raise RuntimeError("Agent not built")

        content = user_msg
        if kb_context:
            content = f"【知识库参考】\n{kb_context}\n\n【用户问题】\n{content}"
        
        try:
            msg = Msg(name="user", content=content, role="user")
            
            # 🔹 统计输入 Token
            if self._token_counter:
                input_tokens = await self._token_counter.count([{"role": "user", "content": content}])
            else:
                input_tokens = {"total_tokens": 0}
            
            with StepContext(self._tracer, self._tracer.step_index + 1, "react_inference", {"input_len": len(content)}) as ctx:
                start = time.time()
                response = await self._agent(msg)
                duration = int((time.time() - start) * 1000)
                
                res_content = response.content if hasattr(response, 'content') else str(response)
                
                # 🔹 统计输出 Token + 记录使用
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
                
                result = {
                    "response": res_content,
                    "session_id": self.session_id,
                    "trace_enabled": self._tracer.enabled,
                    "token_usage": total_usage
                }
                
                # 刷盘 Trace
                if self._tracer.enabled:
                    await self._tracer.flush()
                    
                return result

        except Exception as e:
            logger.error(f"Agent run failed", error=str(e))
            if self._tracer:
                await self._tracer.flush()
            raise