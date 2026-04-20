# backend/services/multimodal_processor.py
import base64
import io
import os
from typing import List, Dict, Any, Optional
from fastapi import UploadFile
from PIL import Image
from backend.core.logger import logger

class MultimodalProcessor:
    """
    多模态输入处理器
    负责：文件类型识别、图片压缩转 Base64、文档文本提取、
           构建 AgentScope 兼容的 Msg content 块列表
    """
    SUPPORTED_IMAGE_EXTS = {"png", "jpg", "jpeg", "gif", "webp"}
    SUPPORTED_TEXT_EXTS = {"txt", "md", "csv"}
    MAX_IMAGE_DIM = 2048  # VLM 输入建议尺寸上限
    MAX_IMAGE_SIZE_MB = 10

    @classmethod
    async def process_uploads(
        cls,
        files: List[UploadFile],
        user_text: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        处理上传文件流，返回 AgentScope Msg 兼容的 content blocks
        格式: [{"type": "text", "text": "..."}, {"type": "image_url", "image_url": {"url": "..."}}]
        """
        content_blocks: List[Dict[str, Any]] = []

        # 1. 处理文本输入
        if user_text:
            content_blocks.append({"type": "text", "text": user_text})

        # 2. 处理文件
        for file in files:
            if not file.filename:
                continue

            ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
            file_data = await file.read()

            try:
                if ext in cls.SUPPORTED_IMAGE_EXTS:
                    content_blocks.extend(cls._process_image(file_data))
                elif ext in cls.SUPPORTED_TEXT_EXTS:
                    content_blocks.append(cls._process_text_file(file_data, file.filename))
                else:
                    logger.warning(f"Unsupported file type: {ext}, filename: {file.filename}")
            except Exception as e:
                logger.error(f"Failed to process file {file.filename}: {e}")
                content_blocks.append({
                    "type": "text",
                    "text": f"⚠️ 文件 `{file.filename}` 解析失败: {str(e)}"
                })

        # 兜底：如果没有任何内容块，返回空文本提示
        if not content_blocks:
            content_blocks.append({"type": "text", "text": ""})

        return content_blocks

    @classmethod
    def _process_image(cls, raw_bytes: bytes) -> List[Dict[str, Any]]:
        """压缩图片并转换为 data URI base64 块"""
        # 验证大小
        if len(raw_bytes) > cls.MAX_IMAGE_SIZE_MB * 1024 * 1024:
            raise ValueError(f"Image size exceeds {cls.MAX_IMAGE_SIZE_MB}MB limit")

        img = Image.open(io.BytesIO(raw_bytes))
        # 统一转为 RGB (处理 PNG 透明通道等)
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")

        # 等比缩放
        if img.width > cls.MAX_IMAGE_DIM or img.height > cls.MAX_IMAGE_DIM:
            img.thumbnail((cls.MAX_IMAGE_DIM, cls.MAX_IMAGE_DIM), Image.Resampling.LANCZOS)

        # 编码为 JPEG Base64
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=85)
        b64_str = base64.b64encode(buffer.getvalue()).decode("utf-8")

        return [{
            "type": "image_url",
            "image_url": {"url": f"data:image/jpeg;base64,{b64_str}"}
        }]

    @classmethod
    def _process_text_file(cls, raw_bytes: bytes, filename: str) -> Dict[str, Any]:
        """提取纯文本文件内容"""
        try:
            text = raw_bytes.decode("utf-8", errors="replace")
            return {
                "type": "text",
                "text": f"【附件 `{filename}` 内容】\n{text}"
            }
        except Exception as e:
            return {
                "type": "text",
                "text": f"【附件 `{filename}` 读取失败】\n{str(e)}"
            }