# backend/services/multi_agent/router.py
import json
from typing import Dict, List, Optional, Any
from agentscope.message import Msg
from backend.core.logger import logger
from backend.services.agent_engine import AgentEngine

class MultiAgentRouter:
    """
    多智能体路由与交接引擎
    支持：意图路由 (Router)、顺序交接 (Handoffs)、上下文无损传递
    """
    def __init__(self):
        self._sub_agents: Dict[str, AgentEngine] = {}
        self._router_engine: Optional[AgentEngine] = None
        self._routing_prompt: str = ""

    def configure_router(
        self,
        router_config: Dict[str, Any],
        sub_agents_map: Dict[str, Dict[str, Any]],
        routing_prompt: str
    ):
        """配置路由智能体与子智能体映射"""
        self._router_engine = AgentEngine(agent_id=router_config.get("id", 0))
        self._routing_prompt = routing_prompt.format(
            agents_desc="\n".join([
                f"- {key}: {cfg.get('desc', '专业领域助手')}" 
                for key, cfg in sub_agents_map.items()
            ])
        )
        
        # 预实例化子智能体引擎（延迟加载模型）
        for key, cfg in sub_agents_map.items():
            self._sub_agents[key] = AgentEngine(agent_id=cfg.get("id", 0))
        
        logger.info("MultiAgentRouter configured", agents=list(sub_agents_map.keys()))

    async def route_task(self, user_query: str, session_id: str) -> Dict[str, Any]:
        """意图路由：选择最佳子智能体"""
        if not self._router_engine:
            raise RuntimeError("Router not configured")

        prompt = f"{self._routing_prompt}\n\n用户问题：{user_query}\n请仅返回选择的智能体 key（JSON 格式）：{{\"selected\": \"key\"}}"
        
        # 调用路由智能体
        router_resp = await self._router_engine.run(user_msg=prompt)
        try:
            selected = json.loads(router_resp["response"]).get("selected", "default")
        except:
            selected = "default"  # Fallback

        if selected not in self._sub_agents:
            logger.warning("Invalid route target, fallback to default", target=selected)
            selected = list(self._sub_agents.keys())[0] if self._sub_agents else "default"
            
        return {"selected_agent": selected, "router_trace": router_resp.get("trace", [])}

    async def execute_handoff_chain(
        self,
        chain: List[str],
        initial_query: str,
        session_id: str
    ) -> Dict[str, Any]:
        """顺序交接链：AgentA -> AgentB -> ... -> Final"""
        if not chain:
            raise ValueError("Handoff chain cannot be empty")

        context = initial_query
        execution_log = []

        for i, agent_key in enumerate(chain):
            if agent_key not in self._sub_agents:
                logger.error("Agent not found in chain", key=agent_key)
                continue

            engine = self._sub_agents[agent_key]
            # 构建交接提示
            handoff_prompt = f"【上下文交接】\n{context}\n\n请基于上述内容继续处理当前任务。" if i > 0 else initial_query
            
            try:
                result = await engine.run(user_msg=handoff_prompt)
                context = result.get("response", "")
                execution_log.append({
                    "agent": agent_key,
                    "step": i + 1,
                    "output_len": len(context),
                    "trace": result.get("trace", [])
                })
            except Exception as e:
                logger.error(f"Handoff step {i} failed", agent=agent_key, error=str(e))
                break

        return {
            "final_response": context,
            "execution_log": execution_log,
            "session_id": session_id
        }