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
    """AgentScope 引擎封装层：集成记忆策略、工具链、执行追踪与 Token 统计"""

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
        memory_strategy: str = MemoryStrategy.RING_BUFFER.value,
        enable_tracing: bool = False,
        history: List[Dict] = None
    ) -> ReActAgent:
        """构建并配置 ReAct 智能体"""
        self._tracer = ExecutionTracer(session_id=self.session_id, agent_id=self.agent_id, enabled=enable_tracing)
        
        # 🔹 修复：根据策略传递不同的配置参数
        mem_config = {}
        if memory_strategy == MemoryStrategy.RING_BUFFER.value:
            mem_config = {"window_size": agent_config.get("ring_buffer_size", 5)}
        elif memory_strategy == MemoryStrategy.LONG_TERM.value:
            mem_config = {
                "embed_model_id": agent_config.get("embed_model_id"),
                "retrieval_threshold": 0.65
            }
        elif memory_strategy == MemoryStrategy.COMPRESSED.value:
            mem_config = {
                "llm_model_id": agent_config.get("model_id"),
                "max_context_length": 4000
            }

        try:
            self._memory = MemoryFactory.create(memory_strategy, config=mem_config)
        except Exception as e:
            logger.warning(f"Memory init failed, fallback to RingBuffer", error=str(e))
            self._memory = MemoryFactory.create(MemoryStrategy.RING_BUFFER.value, {"window_size": 5})

        model_id = agent_config.get("model_id")
        if not model_id: raise ValueError("model_id is required")
        model_cfg = await self._config_cache.get_model_by_id(model_id)
        if not model_cfg: raise ValueError(f"Model config not found: {model_id}")

        if enable_tracing:
            self._token_counter = TokenCounter(model_name=model_cfg["model_name"], agent_id=self.agent_id)

        as_model_config = {
            "config_name": model_cfg["name"],
            "model_type": "openai_chat",
            "model_name": model_cfg["model_name"],
            "api_key": model_cfg["api_key"],
            "base_url": model_cfg["base_url"].rstrip("/"),
            "stream": True,
            **model_cfg.get("hyperparams", {})
        }

        toolkit = Toolkit()
        if tool_names:
            for tool_name in tool_names:
                meta = tool_registry.get_tool(tool_name)
                if meta:
                    toolkit.register_tool_function(
                        tool_registry.execute, name=tool_name,
                        description=meta["description"], parameters=meta["parameters"]
                    )

        self._agent = ReActAgent(
            name=agent_config.get("name", "Agent"),
            sys_prompt=sys_prompt,
            model_config=as_model_config,
            toolkit=toolkit if toolkit.tools else None,
            memory=True,
            max_retries=2
        )
        logger.info(f"AgentEngine built: strategy={memory_strategy}, tracing={enable_tracing}")
        return self._agent

    async def run(self, user_msg: str, kb_context: str = None) -> Dict[str, Any]:
        """执行推理流"""
        if not self._agent: raise RuntimeError("Agent not built")

        try:
            history = self._agent.memory.get_memory() if hasattr(self._agent, "memory") else []
            enhanced_context = await self._memory.get_context(self.agent_id, query=user_msg, history=history)
            
            extra_sys = ""
            if enhanced_context:
                extra_sys += "\n" + "\n".join([m["content"] for m in enhanced_context if m.get("role") == "system"])
            if kb_context:
                extra_sys += f"\n{kb_context}"
            
            if extra_sys.strip():
                self._agent.sys_prompt += extra_sys

            msg = Msg(name="user", content=user_msg, role="user")
            
            with StepContext(self._tracer, self._tracer.step_index + 1, "react_execution", {"input_len": len(user_msg)}) as ctx:
                start = time.time()
                response = await self._agent(msg)
                duration = int((time.time() - start) * 1000)
                
                res_content = response.content if hasattr(response, "content") else str(response)
                
                if self._token_counter:
                    input_tokens = await self._token_counter.count([{"role": "user", "content": user_msg}])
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
                ctx.output_data = {"output_len": len(res_content), "latency_ms": duration}

                await self._memory.store_fragment(self.agent_id, user_msg, {"type": "user_query"})
                await self._memory.store_fragment(self.agent_id, res_content, {"type": "assistant_reply"})

                if self._tracer.enabled:
                    await self._tracer.flush()

                return {"response": res_content, "session_id": self.session_id, "token_usage": total_usage, "trace_enabled": self._tracer.enabled}

        except Exception as e:
            logger.error("Agent execution failed", error=str(e))
            if self._tracer: await self._tracer.flush()
            raise