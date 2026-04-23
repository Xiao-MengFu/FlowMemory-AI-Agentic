# backend/services/multi_agent/router.py
from typing import Dict, List, Optional, Any
from agentscope.agent import ReActAgent
from backend.core.logger import logger
from backend.services.agent_engine import AgentEngine

class RouterAgent:
    """
    路由智能体：根据用户意图分发任务给子智能体
    支持：意图分类 → 智能体选择 → 上下文传递 → 结果聚合
    """
    
    def __init__(self, router_agent_id: int, sub_agents: Dict[str, AgentEngine]):
        """
        :param router_agent_id: 路由智能体 ID
        :param sub_agents: {agent_key: AgentEngine} 子智能体映射
        """
        self.router_agent_id = router_agent_id
        self.sub_agents = sub_agents
        self._router_engine: Optional[AgentEngine] = None
    
    async def initialize_router(self, router_config: Dict[str, Any]):
        """初始化路由智能体"""
        self._router_engine = AgentEngine(agent_id=self.router_agent_id)
        await self._router_engine.build_agent(
            agent_config=router_config,
            sys_prompt="""你是一个智能任务路由助手。请分析用户问题，判断最适合处理的子智能体。
可用的子智能体：
{sub_agents_desc}

请仅返回子智能体的 key，格式：{"selected_agent": "key"}
""",
            enable_tracing=False
        )
    
    async def route_task(self, user_query: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        """
        路由任务：选择子智能体并执行
        :return: {selected_agent: str, result: Any, trace: List}
        """
        # 1. 路由决策
        sub_agents_desc = "\n".join([
            f"- {key}: {cfg.get('description', 'No description')}" 
            for key, cfg in context.get('sub_agents_config', {}).items()
        ]) if context else ""
        
        router_prompt = f"""用户问题：{user_query}
可用的子智能体：
{sub_agents_desc}

请返回选择的智能体 key（JSON 格式）："""
        
        if not self._router_engine:
            raise RuntimeError("Router agent not initialized")
        
        route_result = await self._router_engine.run(user_msg=router_prompt)
        selected_key = self._parse_router_response(route_result.get("response", ""))
        
        if selected_key not in self.sub_agents:
            logger.warning("Invalid agent key selected", key=selected_key)
            selected_key = list(self.sub_agents.keys())[0]  # fallback
        
        # 2. 执行子智能体
        sub_engine = self.sub_agents[selected_key]
        result = await sub_engine.run(
            user_msg=user_query,
            kb_context=context.get('kb_context') if context else None
        )
        
        return {
            "selected_agent": selected_key,
            "result": result,
            "trace": result.get("trace", [])
        }
    
    def _parse_router_response(self, response: str) -> str:
        """解析路由响应，提取 agent key"""
        import json
        import re
        try:
            # 尝试解析 JSON
            match = re.search(r'\{[^}]+\}', response)
            if match:
                data = json.loads(match.group())
                return data.get("selected_agent", "")
        except:
            pass
        # fallback: 提取第一个单词作为 key
        return response.strip().split()[0] if response.strip() else ""