# backend/services/agent_engine.py
import json
from typing import Dict, List, Optional, Any
from agentscope.agent import ReActAgent
from agentscope.message import Msg
from agentscope.tool import Toolkit
from backend.core.logger import logger
from backend.core.config_cache import ConfigCache
from backend.services.tool_registry import tool_registry
from backend.models.schemas import ModelType

class AgentEngine:
    """
    AgentScope 引擎封装层
    负责：模型配置加载 + Tool 注册 + ReActAgent 实例化 + 执行回调
    """
    
    def __init__(self, agent_id: int = None, session_id: str = None):
        self.agent_id = agent_id
        self.session_id = session_id
        self._agent: Optional[ReActAgent] = None
        self._config_cache = ConfigCache()
    
    async def build_agent(
        self,
        agent_config: Dict[str, Any],
        sys_prompt: str,
        tool_names: List[str] = None,
        mcp_servers: List[Dict] = None
    ) -> ReActAgent:
        """
        构建 ReActAgent 实例
        :param agent_config: 智能体配置（含 model_id 等）
        :param sys_prompt: 系统提示词
        :param tool_names: 启用的工具名称列表
        :param mcp_servers: MCP 服务器配置列表
        """
        # 1. 加载模型配置（缓存优先）
        model_id = agent_config.get("model_id")
        if not model_id:
            raise ValueError("model_id is required in agent_config")
        
        model_cfg = await self._config_cache.get_model_by_id(model_id)
        if not model_cfg:
            raise ValueError(f"Model config not found: {model_id}")
        
        # 2. 转换为 AgentScope 模型配置格式
        as_model_config = {
            "config_name": model_cfg["name"],
            "model_type": "openai_chat" if model_cfg["type"] in [ModelType.LLM.value, ModelType.VLM.value] else "openai_chat",
            "model_name": model_cfg["model_name"],
            "api_key": model_cfg["api_key"],
            "base_url": model_cfg["base_url"],
            **model_cfg.get("hyperparams", {})
        }
        
        # 3. 创建 Toolkit 并注册工具
        toolkit = Toolkit()
        
        # 注册内置工具
        if tool_names:
            for tool_name in tool_names:
                tool_meta = tool_registry.get_tool(tool_name)
                if tool_meta:
                    # 转换为 AgentScope 工具格式
                    as_tool = tool_registry.to_agent_scope_format(tool_name)
                    if as_tool:
                        # 动态创建工具函数包装器
                        def make_wrapper(tn):
                            async def wrapper(**kwargs):
                                return await tool_registry.execute(tn, **kwargs)
                            return wrapper
                        toolkit.register_tool_function(
                            make_wrapper(tool_name),
                            name=tool_name,
                            description=tool_meta["description"],
                            parameters=tool_meta["parameters"]
                        )
                        logger.debug("Tool registered to toolkit", name=tool_name)
        
        # 4. 注册 MCP 客户端（预留 HTTP 支持）
        if mcp_servers:
            for mcp_cfg in mcp_servers:
                try:
                    from agentscope.mcp import HttpStatefulClient
                    mcp_client = HttpStatefulClient(
                        name=mcp_cfg.get("name", "mcp_client"),
                        url=mcp_cfg["url"],
                        transport="http"
                    )
                    toolkit.register_mcp_client(mcp_client)
                    logger.info("MCP client registered", name=mcp_cfg.get("name"))
                except ImportError:
                    logger.warning("MCP module not available, skip registration")
        
        # 5. 创建 ReActAgent 实例
        self._agent = ReActAgent(
            name=agent_config.get("name", "Agent"),
            sys_prompt=sys_prompt,
            model_config=as_model_config,
            toolkit=toolkit if toolkit.tools else None,
            memory=True,  # 启用内置记忆
            max_retries=3
        )
        
        logger.info("ReActAgent built successfully", agent_id=self.agent_id, tools=len(tool_names or []))
        return self._agent
    
    async def run(
        self,
        user_msg: str,
        files: List[str] = None,
        kb_context: str = None
    ) -> Dict[str, Any]:
        """
        执行智能体推理
        :return: {response: str, trace: List[Dict], token_usage: Dict}
        """
        if not self._agent:
            raise RuntimeError("Agent not built. Call build_agent() first.")
        
        # 构建输入消息
        content = []
        
        # 添加 RAG 上下文（如果启用）
        if kb_context:
            content.append(f"【相关知识】\n{kb_context}\n【问题】\n")
        
        content.append(user_msg)
        
        # 处理多模态文件（预留）
        if files:
            # AgentScope 原生支持图片输入，此处预留扩展
            logger.debug("Files attached", count=len(files))
        
        # 执行 ReAct 推理
        try:
            # 创建消息对象
            msg = Msg(name="user", content="".join(content), role="user")
            
            # 执行并收集轨迹（通过钩子）
            response = await self._agent(msg)
            
            # 提取结果
            result = {
                "response": response.content if hasattr(response, "content") else str(response),
                "trace": [],  # 后续接入 ExecutionTracer 后填充
                "token_usage": {}  # 后续接入 TokenCounter 后填充
            }
            
            logger.info("Agent execution completed", session_id=self.session_id)
            return result
            
        except Exception as e:
            logger.error("Agent execution failed", error=str(e), exc_info=True)
            raise

    def get_agent(self) -> Optional[ReActAgent]:
        """获取当前 Agent 实例"""
        return self._agent