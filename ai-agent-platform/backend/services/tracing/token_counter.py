# # backend/services/tracing/token_counter.py
# from typing import Dict, Any
# from backend.core.logger import logger

# class TokenCounter:
#     """轻量级 Token 统计器，兼容 OpenAI/AgentScope 响应头"""
#     @staticmethod
#     def extract_usage(response: Any) -> Dict[str, int]:
#         try:
#             if hasattr(response, "usage"):
#                 usage = response.usage
#                 return {
#                     "prompt_tokens": getattr(usage, "prompt_tokens", 0),
#                     "completion_tokens": getattr(usage, "completion_tokens", 0),
#                     "total_tokens": getattr(usage, "total_tokens", 0)
#                 }
#             if isinstance(response, dict) and "usage" in response:
#                 return response["usage"]
#         except Exception as e:
#             logger.warning("Token usage extraction failed", error=str(e))
#         return {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}