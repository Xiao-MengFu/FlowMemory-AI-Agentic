# backend/services/vlm_service.py
import asyncio
from typing import List, Dict, Any, AsyncGenerator, Optional
from agentscope.model import OpenAIChatModel
from agentscope.message import Msg
from backend.core.logger import logger
from backend.core.config_cache import ConfigCache
from backend.models.schemas import ModelType

class VLMService:
    """
    VLM/LLM 统一调用封装（AgentScope 原生适配）
    基于 OpenAIChatModel，兼容 OpenAI 协议，支持多模态内容块与流式输出
    """
    _cache: Dict[str, OpenAIChatModel] = {}
    _lock = asyncio.Lock()

    @classmethod
    async def get_model(cls, model_id: int) -> OpenAIChatModel:
        """懒加载模型实例（带内存缓存）"""
        # ✅ 修复：移除缓存键名末尾空格
        cache_key = f"model_{model_id}"
        if cache_key in cls._cache:
            return cls._cache[cache_key]

        async with cls._lock:
            if cache_key in cls._cache:
                return cls._cache[cache_key]

            model_cfg = await ConfigCache().get_model_by_id(model_id)
            if not model_cfg:
                raise ValueError(f"Model config not found: {model_id}")

            # ✅ 修复：移除字典键名访问空格
            if model_cfg["type"] not in [ModelType.LLM.value, ModelType.VLM.value, ModelType.MULTIMODAL.value]:
                raise ValueError(f"Unsupported model type for VLM service: {model_cfg['type']}")

            # AgentScope OpenAIChatModel 标准初始化
            model = OpenAIChatModel(
                model_name=model_cfg["model_name"],
                api_key=model_cfg["api_key"],
                stream=True,
                base_url=model_cfg["base_url"].rstrip("/"),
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
        """
        model = await cls.get_model(model_id)
        
        try:
            # AgentScope 模型调用（返回异步生成器）
            response_gen = await model(messages=messages, stream=stream)
            
            if stream:
                async for chunk in response_gen:
                    # ✅ 增强流式解析逻辑：兼容 AgentScope 不同版本返回格式 (str / Msg / list)
                    if isinstance(chunk, str):
                        yield chunk
                    elif hasattr(chunk, 'content') and chunk.content:
                        if isinstance(chunk.content, str):
                            yield chunk.content
                        elif isinstance(chunk.content, list):
                            for block in chunk.content:
                                if isinstance(block, dict) and block.get("type") == "text":
                                    yield block.get("text", "")
                                elif isinstance(block, str):
                                    yield block
                    else:
                        # 兼容 fallback
                        content = getattr(chunk, 'text', '') or getattr(chunk, 'message', '')
                        if content:
                            yield str(content)
            else:
                # 非流式：收集完整响应
                full_response = ""
                async for chunk in response_gen:
                    if isinstance(chunk, str):
                        full_response += chunk
                    elif hasattr(chunk, 'content') and chunk.content:
                        if isinstance(chunk.content, str):
                            full_response += chunk.content
                        elif isinstance(chunk.content, list):
                            for block in chunk.content:
                                if isinstance(block, dict) and block.get("type") == "text":
                                    full_response += block.get("text", "")
                                elif isinstance(block, str):
                                    full_response += block
                yield full_response
                
        except Exception as e:
            logger.error("VLM call failed", model_id=model_id, error=str(e), exc_info=True)
            yield f"\n\n⚠️ 模型调用异常: {str(e)}"