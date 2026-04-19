# backend/services/tool_registry.py
import asyncio
import inspect
import json
from typing import Callable, Dict, Any, List, Optional, Union
from pydantic import BaseModel, Field, create_model
from backend.core.logger import logger

class ToolMetadata(BaseModel):
    """工具元数据定义"""
    name: str = Field(..., description="工具唯一标识")
    description: str = Field(..., description="工具功能描述")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="JSON Schema 格式参数定义")
    returns: Dict[str, Any] = Field(default_factory=dict, description="返回值类型描述")
    is_async: bool = Field(default=False, description="是否为异步工具")
    is_stream: bool = Field(default=False, description="是否为流式工具")
    tags: List[str] = Field(default_factory=list, description="工具标签，用于分类筛选")

class ToolRegistry:
    """
    工具注册中心 - 单例模式
    支持同步/异步/流式工具注册，自动解析函数签名生成 JSON Schema
    """
    _instance: Optional["ToolRegistry"] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._tools: Dict[str, Dict] = {}
            cls._instance._functions: Dict[str, Callable] = {}
        return cls._instance

    def register(
        self,
        name: str = None,
        description: str = None,
        tags: List[str] = None,
        parameters: Dict[str, Any] = None
    ):
        """
        装饰器：注册工具函数
        用法:
            @tool_registry.register(name="search_web", description="搜索网络信息")
            def search_web(query: str) -> str:
                ...
        """
        def decorator(func: Callable):
            nonlocal name, description, parameters
            
            # 自动推导工具名称
            tool_name = name or func.__name__
            
            # 自动解析函数签名生成参数定义
            sig = inspect.signature(func)
            if parameters is None:
                parameters = self._infer_parameters(sig)
            
            # 检测函数类型
            is_async = asyncio.iscoroutinefunction(func)
            is_stream = inspect.isgeneratorfunction(func) or inspect.isasyncgenfunction(func)
            
            # 构建元数据
            metadata = ToolMetadata(
                name=tool_name,
                description=description or func.__doc__ or "No description",
                parameters=parameters,
                returns={"type": str(sig.return_annotation)},
                is_async=is_async,
                is_stream=is_stream,
                tags=tags or []
            )
            
            # 注册到中心
            self._tools[tool_name] = metadata.model_dump()
            self._functions[tool_name] = func
            
            logger.info("Tool registered", name=tool_name, is_async=is_async, stream=is_stream)
            return func
        return decorator

    def _infer_parameters(self, sig: inspect.Signature) -> Dict[str, Any]:
        """根据函数签名自动推断 JSON Schema 参数定义"""
        properties = {}
        required = []
        
        for param_name, param in sig.parameters.items():
            # 跳过 self/cls
            if param_name in ("self", "cls"):
                continue
            
            param_type = param.annotation if param.annotation != inspect.Parameter.empty else str
            param_default = param.default if param.default != inspect.Parameter.empty else None
            
            # 转换 Python 类型 -> JSON Schema 类型
            json_type = self._python_type_to_json(param_type)
            
            prop_schema = {"type": json_type}
            if param_default is not None:
                prop_schema["default"] = param_default
            
            properties[param_name] = prop_schema
            if param_default is None:
                required.append(param_name)
        
        return {
            "type": "object",
            "properties": properties,
            "required": required
        }

    def _python_type_to_json(self, py_type) -> str:
        """Python 类型 -> JSON Schema 类型映射"""
        type_map = {
            str: "string",
            int: "integer",
            float: "number",
            bool: "boolean",
            list: "array",
            dict: "object",
            type(None): "null"
        }
        return type_map.get(py_type, "string")

    def get_tool(self, name: str) -> Optional[Dict]:
        """获取工具元数据"""
        return self._tools.get(name)

    def list_tools(self, tag: str = None) -> List[Dict]:
        """列出工具（支持按标签过滤）"""
        tools = list(self._tools.values())
        if tag:
            tools = [t for t in tools if tag in t.get("tags", [])]
        return tools

    async def execute(self, name: str, **kwargs) -> Any:
        """执行工具函数"""
        if name not in self._functions:
            raise ValueError(f"Tool not found: {name}")
        
        func = self._functions[name]
        metadata = self._tools[name]
        
        try:
            if metadata["is_stream"]:
                # 流式工具：返回生成器
                result = func(**kwargs)
                if metadata["is_async"]:
                    return [chunk async for chunk in result]
                else:
                    return list(result)
            elif metadata["is_async"]:
                return await func(**kwargs)
            else:
                # 同步工具：在线程池中执行避免阻塞
                loop = asyncio.get_event_loop()
                return await loop.run_in_executor(None, lambda: func(**kwargs))
        except Exception as e:
            logger.error("Tool execution failed", name=name, error=str(e))
            raise

    def unregister(self, name: str) -> bool:
        """注销工具"""
        if name in self._tools:
            del self._tools[name]
            del self._functions[name]
            logger.info("Tool unregistered", name=name)
            return True
        return False

    def to_agent_scope_format(self, name: str) -> Optional[Dict]:
        """转换为 AgentScope 工具格式"""
        metadata = self._tools.get(name)
        if not metadata:
            return None
        
        return {
            "name": metadata["name"],
            "description": metadata["description"],
            "parameters": metadata["parameters"]
        }

# 全局单例实例
tool_registry = ToolRegistry()