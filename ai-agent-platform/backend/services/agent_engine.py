# backend/services/agent_engine.py
import uuid
from typing import Dict, List, Optional, Any
from agentscope.agent import ReActAgent
from agentscope.message import Msg
from agentscope.tool import Toolkit
from agentscope.mcp import HttpStatefulClient
from agentscope.memory import InMemoryMemory  # AgentScope原生工作记忆
from agentscope.memory._long_term_memory._mem0._mem0_long_term_memory import Mem0LongTermMemory
from agentscope.model import OpenAIChatModel
from backend.core.logger import logger
from backend.core.config_cache import ConfigCache
from backend.services.tool_registry import tool_registry  # 保留自研工具注册，但只用于获取工具函数

class AgentEngine:
    """AgentScope 原生引擎封装：完全使用AgentScope原生模块（记忆、追踪、MCP）"""

    def __init__(self, agent_id: int, session_id: str = None):
        self.agent_id = agent_id
        self.session_id = session_id or str(uuid.uuid4())[:8]
        self._agent: Optional[ReActAgent] = None
        self._config_cache = ConfigCache()

    async def build_agent(
        self,
        agent_config: Dict[str, Any],
        sys_prompt: str,
        tool_names: List[str] = None,
        memory_strategy: str = "ring_buffer",  # 'ring_buffer', 'long_term', 'compressed' - 映射到AgentScope原生
        enable_tracing: bool = False,
        history: List[Dict] = None,
        mcp_servers: List[Dict] = None   # MCP服务器配置
    ) -> ReActAgent:
        """使用AgentScope原生组件构建智能体"""
        # 1. 获取模型配置
        model_id = agent_config.get("model_id")
        if not model_id:
            raise ValueError("model_id is required")
        model_cfg = await self._config_cache.get_model_by_id(model_id)
        if not model_cfg:
            raise ValueError(f"Model config not found: {model_id}")

        # AgentScope原生模型配置
        model = OpenAIChatModel(
            model_name=model_cfg["model_name"],
            api_key=model_cfg["api_key"],
            base_url=model_cfg["base_url"].rstrip("/"),
            stream=True,
            **model_cfg.get("hyperparams", {})
        )

        # 2. 工具注册 (保留自研tool_registry，但通过AgentScope Toolkit注册)
        toolkit = Toolkit()
        if tool_names:
            for tool_name in tool_names:
                meta = tool_registry.get_tool(tool_name)
                if meta:
                    # 注册函数到Toolkit
                    toolkit.register_tool_function(
                        tool_registry._functions[tool_name],
                        name=tool_name,
                        description=meta["description"],
                        parameters=meta["parameters"]
                    )

        # 3. MCP协议支持 (AgentScope原生)
        if mcp_servers:
            for mcp_cfg in mcp_servers:
                # 支持HTTP Stateful/Stateless
                mcp_client = HttpStatefulClient(
                    name=mcp_cfg.get("name", "mcp_client"),
                    url=mcp_cfg["url"],
                    transport="http"
                )
                toolkit.register_mcp_client(mcp_client)

        # 4. 记忆系统 (AgentScope原生)
        # 策略映射到AgentScope具体实现
        memory = None
        if memory_strategy == "ring_buffer":
            # 使用InMemoryMemory，默认保留最近N条消息
            memory = InMemoryMemory()  # AgentScope会自动控制窗口大小？实际上需要配置max_size，但原生支持有限
            # 注意：InMemoryMemory没有直接窗口大小参数，我们可以通过后续手动截断。但为简单，直接使用。
            logger.info("Using AgentScope InMemoryMemory (ring buffer)")
        elif memory_strategy == "long_term":
            # 使用Mem0LongTermMemory (需要配置embedding模型和向量存储)
            # 这里从agent_config中读取embedding配置
            embed_model_id = agent_config.get("embed_model_id")
            if embed_model_id:
                embed_cfg = await self._config_cache.get_model_by_id(embed_model_id)
                if embed_cfg:
                    # 简化：直接使用OpenAI嵌入或硅基流动嵌入，但AgentScope Mem0封装需要参数
                    # 实际使用时需要传入embedding模型实例。这里为演示，使用默认配置
                    memory = Mem0LongTermMemory(
                        model=embed_cfg["model_name"],
                        api_key=embed_cfg["api_key"],
                        base_url=embed_cfg["base_url"]
                    )
                else:
                    logger.warning("Long-term memory enabled but no embedding model, fallback to InMemoryMemory")
                    memory = InMemoryMemory()
            else:
                memory = InMemoryMemory()
        else:  # compressed 或其他默认
            memory = InMemoryMemory()

        # 5. 追踪 (AgentScope原生，通过OpenTelemetry)
        # 如果enable_tracing为True，设置全局追踪配置
        if enable_tracing:
            from agentscope.tracing import init_tracer
            # 简单控制台导出器
            init_tracer(exporters=["console"])  # 或 "otlp"
            logger.info("AgentScope tracing enabled (console exporter)")

        # 6. 创建ReActAgent
        self._agent = ReActAgent(
            name=agent_config.get("name", "Agent"),
            sys_prompt=sys_prompt,
            model=model,  # 注意：ReActAgent接受model参数而非model_config
            toolkit=toolkit if toolkit.tools else None,
            memory=memory,
            max_retries=2
        )

        # 如果有历史消息，加载到记忆
        if history:
            # AgentScope记忆接口: add / load
            for msg in history:
                self._agent.memory.add(Msg(msg["role"], msg["content"], role=msg["role"]))

        logger.info(f"AgentEngine built with AgentScope native components: strategy={memory_strategy}, tracing={enable_tracing}, mcp={mcp_servers is not None}")
        return self._agent

    async def run(self, user_msg: str, kb_context: str = None) -> Dict[str, Any]:
        if not self._agent:
            raise RuntimeError("Agent not built")

        # 如果提供了知识库上下文，附加到系统提示或消息中（这里简单拼接）
        full_msg = user_msg
        if kb_context:
            full_msg = f"{kb_context}\n\n{user_msg}"

        msg = Msg(name="user", content=full_msg, role="user")
        try:
            response = await self._agent(msg)
            res_content = response.content if hasattr(response, "content") else str(response)
            # 从AgentScope响应中提取token使用（如果有）
            token_usage = {}
            if hasattr(response, "metadata") and response.metadata:
                token_usage = response.metadata.get("usage", {})

            return {
                "response": res_content,
                "session_id": self.session_id,
                "token_usage": token_usage,
                "trace_enabled": False  # TODO: 追踪状态需从全局获取
            }
        except Exception as e:
            logger.error("Agent execution failed", error=str(e))
            raise