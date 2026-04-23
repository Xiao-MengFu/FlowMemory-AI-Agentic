# backend/services/pipeline_engine.py
import asyncio
from typing import Dict, List, Any, Optional
from backend.core.logger import logger
from backend.services.agent_engine import AgentEngine
from backend.services.rag_service import RAGService

class PipelineEngine:
    """
    Pipeline 执行引擎
    基于拓扑排序执行节点，支持并行计算与上下文 (Context) 传递
    """
    
    @staticmethod
    async def execute_graph(
        graph: Dict[str, Any],
        initial_inputs: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        执行工作流图
        :param graph: { nodes: [{id, type, data}], edges: [{source, target}] }
        :param initial_inputs: 初始输入参数 { "query": "..." }
        """
        nodes = {n['id']: n for n in graph.get('nodes', [])}
        edges = graph.get('edges', [])
        
        context = dict(initial_inputs)
        results = {}
        
        # 1. 简单的拓扑排序 (按层级或依赖顺序)
        # 这里为了简化，我们假设用户已经按顺序排列节点，
        # 或者使用一个简单的按入度遍历的算法。
        
        execution_order = PipelineEngine._topological_sort(nodes, edges)
        
        logger.info(f"Pipeline execution started with {len(execution_order)} steps")

        # 2. 顺序执行
        for node_id in execution_order:
            node = nodes[node_id]
            node_type = node.get('type', 'default')
            node_data = node.get('data', {})
            
            logger.debug(f"Executing node {node_id} ({node_type})")
            
            # 提取依赖输入 (来自连接的 source 节点)
            input_value = await PipelineEngine._resolve_inputs(node_id, edges, results, context)
            
            try:
                output = await PipelineEngine._run_node(node_type, node_data, input_value)
                results[node_id] = output
                
                # 如果是最后节点，保存结果
                is_final = not any(e['source'] == node_id for e in edges)
                if is_final:
                    context['__final_output__'] = output
                    
            except Exception as e:
                logger.error(f"Node {node_id} failed", error=str(e))
                results[node_id] = {"error": str(e)}
                context[f'error_{node_id}'] = str(e)

        return {
            "results": results,
            "final_output": context.get('__final_output__', "No output generated")
        }

    @staticmethod
    def _topological_sort(nodes: Dict, edges: List[Dict]) -> List[str]:
        """简单的拓扑排序"""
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
        """解析节点输入：获取所有 source 节点的输出"""
        incoming = [e for e in edges if e['target'] == node_id]
        
        # 如果没有入边，尝试从 initial context 获取 (通常叫 'query' 或 'input')
        if not incoming:
            return context.get('query', context.get('input', ''))
        
        # 如果有入边，获取前序节点的输出
        # 简化逻辑：取第一个 source 的输出，或者将所有源输出合并
        source_ids = [e['source'] for e in incoming]
        source_outputs = [results.get(sid) for sid in source_ids if sid in results]
        
        # 如果是多个输入，拼接字符串
        if len(source_outputs) > 1:
            return "\n\n---\n\n".join([str(o) for o in source_outputs])
        
        return source_outputs[0] if source_outputs else ""

    @staticmethod
    async def _run_node(node_type: str, data: Dict, input_value: Any) -> Any:
        """根据节点类型执行具体逻辑"""
        
        if node_type == 'agent':
            # 调用 Agent
            agent_id = data.get('agentId')
            prompt = data.get('promptTemplate', '{input}')
            prompt = prompt.replace('{input}', str(input_value))
            
            engine = AgentEngine(agent_id=agent_id)
            # 此处假设 agent 已有 config，实际应从 DB 加载
            # 简化演示：直接调用 run
            return await engine.run(user_msg=prompt)
            
        elif node_type == 'rag':
            # 调用 RAG 检索
            kb_id = data.get('kbId')
            return await RAGService.search(kb_id, query=str(input_value), top_k=3)
            
        elif node_type == 'tool':
            tool_name = data.get('toolName')
            from backend.services.tool_registry import tool_registry
            return await tool_registry.execute(tool_name, query=str(input_value))
            
        elif node_type == 'llm':
            # 直接调用模型 (需要 model_id)
            from backend.services.vlm_service import VLMService
            messages = [{"role": "user", "content": [{"type": "text", "text": str(input_value)}]}]
            response = ""
            async for token in VLMService.chat_completion(model_id=data.get('modelId'), messages=messages, stream=False):
                response += token
            return response
            
        else:
            return input_value