# backend/services/agent_engine.py
import uuid
from typing import Dict, List, Optional, Any
from agentscope.agent import ReActAgent
from agentscope.message import Msg
from agentscope.tool import Toolkit
from agentscope.mcp import HttpStatefulClient
from agentscope.memory import InMemoryMemory
from agentscope.model import OpenAIChatModel
from agentscope.formatter import OpenAIChatFormatter
from backend.core.logger import logger
from backend.core.config_cache import ConfigCache
from backend.services.tool_registry import tool_registry

class AgentEngine:
    def __init__(self, agent_id: int, session_id: str = None):
        self.agent_id = agent_id
        self.session_id = session_id or str(uuid.uuid4())[:8]
        self._agent: Optional[ReActAgent] = None

    async def build_agent(
        self,
        agent_config: Dict[str, Any],
        sys_prompt: str,
        tool_names: List[str] = None,
        memory_strategy: str = "ring_buffer",
        enable_tracing: bool = False,
        history: List[Dict] = None,
        mcp_servers: List[Dict] = None
    ) -> ReActAgent:
        model_id = agent_config.get("model_id")
        if not model_id:
            raise ValueError("model_id is required")
        model_cfg = await ConfigCache().get_model_by_id(model_id)
        if not model_cfg:
            raise ValueError(f"Model config not found: {model_id}")

        generate_kwargs = model_cfg.get("hyperparams", {})
        # 创建模型实例，增加超时参数（某些版本支持 timeout，这里尝试传递）
        model = OpenAIChatModel(
            model_name=model_cfg["model_name"],
            api_key=model_cfg["api_key"],
            base_url=model_cfg["base_url"].rstrip("/"),
            stream=True,
            generate_kwargs=generate_kwargs,
            timeout=60  # 增加超时时间到60秒
        )

        toolkit = Toolkit()
        if tool_names:
            for tool_name in tool_names:
                meta = tool_registry.get_tool(tool_name)
                if meta:
                    toolkit.register_tool_function(
                        tool_registry._functions[tool_name],
                        name=tool_name,
                        description=meta["description"],
                        parameters=meta["parameters"]
                    )

        if mcp_servers:
            for mcp_cfg in mcp_servers:
                mcp_client = HttpStatefulClient(
                    name=mcp_cfg.get("name", "mcp_client"),
                    url=mcp_cfg["url"],
                    transport="http"
                )
                toolkit.register_mcp_client(mcp_client)

        memory = InMemoryMemory()
        formatter = OpenAIChatFormatter()

        # 暂时禁用 tracing（避免导入错误）
        if enable_tracing:
            logger.warning("Tracing is currently disabled due to import issues. Set enable_tracing=False to suppress this warning.")

        self._agent = ReActAgent(
            name=agent_config.get("name", "Agent"),
            sys_prompt=sys_prompt,
            model=model,
            formatter=formatter,
            toolkit=toolkit if toolkit.tools else None,
            memory=memory
        )

        if history:
            for msg in history:
                self._agent.memory.add(Msg(msg["role"], msg["content"], role=msg["role"]))

        logger.info(f"AgentEngine built: strategy={memory_strategy}, tracing={enable_tracing} (disabled)")
        return self._agent

    async def run(self, user_msg: str, kb_context: str = None) -> Dict[str, Any]:
        if not self._agent:
            raise RuntimeError("Agent not built")

        full_msg = user_msg
        if kb_context:
            full_msg = f"{kb_context}\n\n{user_msg}"

        msg = Msg(name="user", content=full_msg, role="user")
        try:
            response = await self._agent(msg)
            res_content = response.content if hasattr(response, "content") else str(response)
            token_usage = {}
            if hasattr(response, "metadata") and response.metadata:
                token_usage = response.metadata.get("usage", {})
            return {
                "response": res_content,
                "session_id": self.session_id,
                "token_usage": token_usage,
                "trace_enabled": False
            }
        except Exception as e:
            logger.error("Agent execution failed", error=str(e))
            raise