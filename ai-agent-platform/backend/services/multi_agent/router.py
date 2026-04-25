# backend/services/multi_agent/router.py
"""
使用 AgentScope 原生多智能体：路由和顺序交接（不依赖 pipeline.sequential）
"""
import json
from typing import Dict, List, Any, Optional
from agentscope.agent import ReActAgent
from agentscope.message import Msg
from agentscope.model import OpenAIChatModel
from backend.core.logger import logger
from backend.core.config_cache import ConfigCache
from backend.services.agent_engine import AgentEngine

class MultiAgentOrchestrator:
    """基于 AgentScope 原生的多智能体编排器"""

    def __init__(self):
        self._agents: Dict[str, ReActAgent] = {}
        self._router_agent: Optional[ReActAgent] = None
        self._handoff_chain: List[str] = []

    async def register_agent(self, key: str, agent_config: Dict, sys_prompt: str, tool_names: List[str] = None):
        """注册子智能体"""
        engine = AgentEngine(agent_id=agent_config.get("id", 0))
        agent = await engine.build_agent(
            agent_config=agent_config,
            sys_prompt=sys_prompt,
            tool_names=tool_names or [],
            memory_strategy="ring_buffer"
        )
        self._agents[key] = agent
        logger.info(f"Registered agent: {key}")

    async def configure_router(self, router_config: Dict, sub_agents_map: Dict[str, Dict], routing_prompt: str):
        """配置路由智能体"""
        model_id = router_config.get("model_id")
        model_cfg = await ConfigCache().get_model_by_id(model_id) if model_id else None
        if not model_cfg:
            raise ValueError("Router model config not found")

        model = OpenAIChatModel(
            model_name=model_cfg["model_name"],
            api_key=model_cfg["api_key"],
            base_url=model_cfg["base_url"],
            stream=False
        )

        agents_desc = "\n".join([f"- {key}: {info.get('desc', '')}" for key, info in sub_agents_map.items()])
        full_prompt = routing_prompt.format(agents_desc=agents_desc)

        self._router_agent = ReActAgent(
            name="Router",
            sys_prompt=full_prompt,
            model=model,
            toolkit=None,
            memory=False
        )

        # 注册所有子智能体
        for key, info in sub_agents_map.items():
            if key not in self._agents:
                await self.register_agent(key, {"id": info["id"], "model_id": model_id}, info.get("desc", ""))
        logger.info(f"Router configured with {len(sub_agents_map)} sub-agents")

    async def route_task(self, user_query: str, session_id: str) -> Dict[str, Any]:
        """意图路由：选择最佳子智能体"""
        if not self._router_agent:
            raise RuntimeError("Router not configured")

        msg = Msg("user", f"用户问题：{user_query}\n请返回应该调用的智能体key（JSON格式：{{\"selected\": \"key\"}}）", role="user")
        response = await self._router_agent(msg)
        content = response.content

        try:
            selected = json.loads(content).get("selected")
        except:
            selected = list(self._agents.keys())[0] if self._agents else None

        if not selected or selected not in self._agents:
            selected = list(self._agents.keys())[0] if self._agents else None

        if selected:
            sub_agent = self._agents[selected]
            sub_msg = Msg("user", user_query, role="user")
            sub_resp = await sub_agent(sub_msg)
            reply = sub_resp.content
            return {"selected_agent": selected, "response": reply}
        else:
            return {"error": "No agent available"}

    async def execute_handoff_chain(self, chain: List[str], initial_query: str, session_id: str) -> Dict[str, Any]:
        """手动顺序执行交接链（不使用 pipeline.sequential）"""
        if not chain:
            raise ValueError("Handoff chain empty")
        agents = [self._agents[key] for key in chain if key in self._agents]
        if not agents:
            raise ValueError("No valid agents in chain")

        current_message = initial_query
        execution_log = []
        for idx, agent in enumerate(agents):
            msg = Msg("user", current_message, role="user")
            response = await agent(msg)
            current_message = response.content
            execution_log.append({
                "agent": chain[idx],
                "step": idx + 1,
                "output_len": len(current_message)
            })
            logger.debug(f"Handoff step {idx+1} completed by {chain[idx]}")

        return {"final_response": current_message, "execution_log": execution_log}