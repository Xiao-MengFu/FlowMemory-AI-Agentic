# backend/services/vlm_service.py
import asyncio
from typing import List, Dict, Any, AsyncGenerator, Optional
from agentscope.message import Msg
from agentscope.model import OpenAIChatModel  # ✅ 正确类名
from backend.core.logger import logger
from backend.core.config_cache import ConfigCache
from backend.models.schemas import ModelType

class VLMService:
    """
    VLM/LLM 统一调用封装（AgentScope 原生适配）
    基于 OpenAIChatModel，兼容 OpenAI 协议，支持多模态内容块
    """
    _cache: Dict[str, OpenAIChatModel] = {}
    _lock = asyncio.Lock()

    @classmethod
    async def get_model(cls, model_id: int) -> OpenAIChatModel:
        """懒加载模型实例（带内存缓存）"""
        cache_key = f"model_{model_id}"
        if cache_key in cls._cache:
            return cls._cache[cache_key]

        async with cls._lock:
            if cache_key in cls._cache:
                return cls._cache[cache_key]

            model_cfg = await ConfigCache().get_model_by_id(model_id)
            if not model_cfg:
                raise ValueError(f"Model config not found: {model_id}")

            if model_cfg["type"] not in [ModelType.LLM.value, ModelType.VLM.value, ModelType.MULTIMODAL.value]:
                raise ValueError(f"Unsupported model type for VLM service: {model_cfg['type']}")

            # ✅ AgentScope 模型配置格式（参考官方文档）[[20]]
            model = OpenAIChatModel(
                model_name=model_cfg["model_name"],
                api_key=model_cfg["api_key"],
                stream=True,  # 默认启用流式
                client_kwargs={
                    "base_url": model_cfg["base_url"].rstrip("/"),
                },
                generate_kwargs=model_cfg.get("hyperparams", {}),
            )

            cls._cache[cache_key] = model
            logger.info("VLM model initialized", model_id=model_id, name=model_cfg["name"])
            return model

    @classmethod
    async def invalidate_model(cls, model_id: int):
        """模型配置热更新时失效缓存"""
        cache_key = f"model_{model_id}"
        async with cls._lock:
            if cache_key in cls._cache:
                del cls._cache[cache_key]
                logger.info("VLM model cache invalidated", model_id=model_id)

    @classmethod
    async def chat_completion(
        cls,
        model_id: int,
        messages: List[Dict[str, Any]],
        stream: bool = True
    ) -> AsyncGenerator[str, None]:
        """
        执行多模态对话请求（SSE 流式）
        messages 格式: [{"role": "user", "content": [...]}]
        content 支持: [{"type": "text", "text": "..."}, {"type": "image_url", "image_url": {"url": "..."}}]
        """
        model = await cls.get_model(model_id)
        
        try:
            # ✅ 调用 AgentScope 模型（返回异步生成器）[[20]]
            response_gen = await model(messages=messages, stream=stream)
            
            if stream:
                async for chunk in response_gen:
                    # 提取文本内容（兼容 AgentScope ChatResponse 格式）
                    if hasattr(chunk, "content") and chunk.content:
                        for block in chunk.content:
                            if isinstance(block, dict) and block.get("type") == "text":
                                yield block.get("text", "")
                            elif isinstance(block, str):
                                yield block
                    elif isinstance(chunk, str):
                        yield chunk
            else:
                # 非流式：收集所有内容后一次性返回
                full_response = ""
                async for chunk in response_gen:
                    if hasattr(chunk, "content") and chunk.content:
                        for block in chunk.content:
                            if isinstance(block, dict) and block.get("type") == "text":
                                full_response += block.get("text", "")
                            elif isinstance(block, str):
                                full_response += block
                yield full_response
                
        except Exception as e:
            logger.error("VLM call failed", model_id=model_id, error=str(e), exc_info=True)
            yield f"\n\n⚠️ 模型调用异常: {str(e)}"