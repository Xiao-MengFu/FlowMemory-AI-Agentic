# backend/services/tracing/tracer.py
"""
AgentScope原生追踪集成（基于OpenTelemetry）
"""
from typing import Optional
from backend.core.logger import logger

class ExecutionTracer:
    def __init__(self, session_id: str, agent_id: int, enabled: bool = True):
        self.session_id = session_id
        self.agent_id = agent_id
        self.enabled = enabled
        if enabled:
            try:
                from agentscope.tracing import init_tracer
                init_tracer(exporters=["console"])
                logger.info("AgentScope tracing initialized")
            except Exception as e:
                logger.warning(f"Tracing initialization failed: {e}")
                self.enabled = False

    async def flush(self):
        pass

class StepContext:
    def __init__(self, tracer: Optional[ExecutionTracer], step_index: int, step_type: str, input_data: any):
        self.tracer = tracer
        self.step_index = step_index
        self.step_type = step_type
        self.input_data = input_data
        self.output_data = None
        self.token_usage = {}

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        pass