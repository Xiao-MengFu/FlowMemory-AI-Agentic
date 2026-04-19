# backend/models/pydantic_schemas.py
from pydantic import BaseModel, Field, field_validator, ConfigDict
from typing import Optional, Dict, Any, List
from enum import Enum

class ModelType(str, Enum):
    LLM = "llm"
    VLM = "vlm"
    MULTIMODAL = "multimodal"
    TEXT_EMBED = "text_embed"
    MULTIMODAL_EMBED = "multimodal_embed"
    RERANK = "rerank"
    TTS = "tts"
    ASR = "asr"
    OCR = "ocr"

class ModelCreate(BaseModel):
    """创建模型配置请求"""
    name: str = Field(..., min_length=1, max_length=100, description="模型名称")
    type: ModelType = Field(..., description="模型类型")
    base_url: str = Field(..., min_length=10, max_length=500, description="API 基础 URL")
    api_key: str = Field(..., min_length=10, max_length=200, description="API Key")
    model_name: str = Field(..., min_length=1, max_length=200, description="模型标识名")
    hyperparams: Optional[Dict[str, Any]] = Field(
        default_factory=lambda: {"temperature": 0.7, "top_p": 0.9, "max_tokens": 2048},
        description="生成超参数"
    )
    is_default: bool = Field(default=False, description="是否为默认模型")

    @field_validator("hyperparams")
    @classmethod
    def validate_hyperparams(cls, v: Optional[Dict]) -> Dict:
        if v is None:
            return {"temperature": 0.7, "top_p": 0.9, "max_tokens": 2048}
        # 确保温度在合理范围
        if "temperature" in v and not (0 <= v["temperature"] <= 2):
            raise ValueError("temperature must be between 0 and 2")
        return v

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "name": "qwen-vl-pro",
            "type": "vlm",
            "base_url": "https://api.example.com/v1",
            "api_key": "sk-xxx",
            "model_name": "Qwen/Qwen2.5-VL-72B-Instruct",
            "hyperparams": {"temperature": 0.3, "max_tokens": 4096},
            "is_default": True
        }
    })

class ModelUpdate(BaseModel):
    """更新模型配置请求（全字段可选）"""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    type: Optional[ModelType] = None
    base_url: Optional[str] = Field(None, min_length=10, max_length=500)
    api_key: Optional[str] = Field(None, min_length=10, max_length=200)
    model_name: Optional[str] = Field(None, min_length=1, max_length=200)
    hyperparams: Optional[Dict[str, Any]] = None
    is_default: Optional[bool] = None

class ModelResponse(BaseModel):
    """模型配置响应"""
    code: int = Field(20000, description="状态码")
    message: str = Field("success", description="消息")
    data: Optional[Dict[str, Any]] = None
    timestamp: float = Field(default_factory=lambda: __import__("time").time())

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "code": 20000,
            "message": "success",
            "data": {
                "id": 1,
                "name": "qwen-vl-pro",
                "type": "vlm",
                "is_default": True
            },
            "timestamp": 1713528410.123
        }
    })

class ModelListResponse(BaseModel):
    """模型列表响应"""
    code: int = Field(20000)
    message: str = Field("success")
    data: List[Dict[str, Any]] = Field(default_factory=list)
    total: int = Field(0)
    timestamp: float = Field(default_factory=lambda: __import__("time").time())