# backend/services/pipeline_engine.py
import asyncio
from typing import Dict, List, Any, Optional
from sqlalchemy import select
from backend.core.database import AsyncSessionLocal
from backend.core.logger import logger
from backend.models.schemas import AgentConfig
from backend.services.agent_engine import AgentEngine
from backend.services.rag_service import RAGService

class PipelineEngine:
    """Pipeline 执行引擎：基于拓扑排序，支持容错降级与上下文传递"""
    
    @staticmethod
    async def execute_graph(graph: Dict[str, Any], initial_inputs: Dict[str, Any]) -> Dict[str, Any]:
        nodes = {n['id']: n for n in graph.get('nodes', [])}
        edges = graph.get('edges', [])
        context = dict(initial_inputs)
        results = {}
        
        execution_order = PipelineEngine._topological_sort(nodes, edges)
        logger.info(f"Pipeline execution started with {len(execution_order)} steps")

        for node_id in execution_order:
            node = nodes[node_id]
            node_type = node.get('type', 'default')
            node_data = node.get('data', {})
            
            input_value = await PipelineEngine._resolve_inputs(node_id, edges, results, context)
            
            try:
                output = await PipelineEngine._run_node(node_type, node_data, input_value)
                results[node_id] = output
                context[f'out_{node_id}'] = output
                
                is_final = not any(e['source'] == node_id for e in edges)
                if is_final:
                    context['__final_output__'] = output
            except Exception as e:
                logger.error(f"Node {node_id} failed", error=str(e))
                # 🔹 容错：记录错误但继续执行后续节点（可配置）
                results[node_id] = {"error": str(e)}
                context[f'error_{node_id}'] = str(e)
                # 如需严格模式，可取消下面这行：
                # raise

        return {"results": results, "final_output": context.get('__final_output__', "No output generated")}

    @staticmethod
    def _topological_sort(nodes: Dict, edges: List[Dict]) -> List[str]:
        in_degree = {nid: 0 for nid in nodes}
        adj = {nid: [] for nid in nodes}
        for e in edges:
            if e['source'] in nodes and e['target'] in nodes:
                adj[e['source']].append(e['target'])
                in_degree[e['target']] += 1
        
        queue = [nid for nid, degree in in_degree.items() if degree == 0]
        order = []
        while queue:
            curr = queue.pop(0)
            order.append(curr)
            for neighbor in adj[curr]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)
        if len(order) != len(nodes):
            raise ValueError("Cycle detected in pipeline graph")
        return order

    @staticmethod
    async def _resolve_inputs(node_id: str, edges: List, results: Dict, context: Dict) -> Any:
        incoming = [e for e in edges if e['target'] == node_id]
        if not incoming:
            return context.get('query', context.get('input', ''))
        
        source_ids = [e['source'] for e in incoming]
        source_outputs = [results.get(sid) for sid in source_ids if sid in results]
        
        # 过滤错误结果
        valid_outputs = [o for o in source_outputs if not (isinstance(o, dict) and 'error' in o)]
        if not valid_outputs:
            return ""
        if len(valid_outputs) > 1:
            return "\n\n---\n\n".join([str(o) for o in valid_outputs])
        return valid_outputs[0]

    @staticmethod
    async def _run_node(node_type: str, data: Dict, input_value: Any) -> Any:
        if node_type in ('agent', 'default'):
            agent_id = data.get('agentId')
            if not agent_id:
                # 🔹 降级：无 agentId 时直接返回输入（透传模式）
                logger.warning(f"Node missing agentId, passthrough input")
                return input_value
            
            async with AsyncSessionLocal() as session:
                res = await session.execute(select(AgentConfig).where(AgentConfig.id == agent_id))
                agent_cfg = res.scalar_one_or_none()
                
                # 🔹 修复：配置不存在时返回友好错误 + 可选降级
                if not agent_cfg:
                    fallback_mode = data.get('fallback_mode', 'error')  # error | passthrough | mock
                    if fallback_mode == 'passthrough':
                        logger.warning(f"Agent {agent_id} not found, using passthrough")
                        return input_value
                    elif fallback_mode == 'mock':
                        return f"[Mock Response] Received: {input_value}"
                    else:
                        raise ValueError(f"Agent config {agent_id} not found. Please create an agent first.")
                
                cfg = agent_cfg.config_json
                engine = AgentEngine(agent_id=agent_id)
                await engine.build_agent(
                    agent_config=cfg,
                    sys_prompt=data.get('prompt', cfg.get('sys_prompt', '')),
                    tool_names=cfg.get('tool_names', [])
                )
                result = await engine.run(user_msg=str(input_value))
                return result.get("response", "")
                
        elif node_type == 'rag':
            kb_id = data.get('kbId')
            if not kb_id:
                return input_value
            docs = await RAGService.search(kb_id=str(kb_id), query=str(input_value), top_k=3)
            return "\n".join([f"[{i+1}] {d['content']}" for i, d in enumerate(docs)])
            
        elif node_type == 'tool':
            tool_name = data.get('toolName')
            if not tool_name:
                return input_value
            from backend.services.tool_registry import tool_registry
            return await tool_registry.execute(tool_name, query=str(input_value))
            
        else:
            # 未知节点类型：透传输入
            return input_value