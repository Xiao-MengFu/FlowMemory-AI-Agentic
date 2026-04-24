# backend/services/multimodal_processor.py
import base64
import io
import os
from typing import List, Dict, Any, Optional
from fastapi import UploadFile
from PIL import Image
from backend.core.logger import logger

class MultimodalProcessor:
    """多模态输入处理器：图片压缩/Base64、文本提取、格式校验"""
    SUPPORTED_IMAGE_EXTS = {"png", "jpg", "jpeg", "gif", "webp"}
    SUPPORTED_TEXT_EXTS = {"txt", "md", "csv", "json"}
    MAX_IMAGE_DIM = 2048
    MAX_IMAGE_SIZE_MB = 10
    MAX_TEXT_CHARS = 8000

    @classmethod
    async def process_uploads(cls, files: List[UploadFile], user_text: Optional[str] = None) -> List[Dict[str, Any]]:
        content_blocks = []
        if user_text:
            content_blocks.append({"type": "text", "text": user_text})

        for file in files:
            if not file.filename: continue
            ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
            raw = await file.read()

            try:
                if ext in cls.SUPPORTED_IMAGE_EXTS:
                    content_blocks.extend(cls._process_image(raw))
                elif ext in cls.SUPPORTED_TEXT_EXTS:
                    content_blocks.append(cls._process_text(raw, file.filename))
                else:
                    content_blocks.append({"type": "text", "text": f"⚠️ 不支持格式 `.{ext}`，已跳过。"})
            except Exception as e:
                logger.error(f"Multimodal process failed: {file.filename}", error=str(e))
                content_blocks.append({"type": "text", "text": f"⚠️ 文件 `{file.filename}` 解析异常。"})

        return content_blocks or [{"type": "text", "text": ""}]

    @classmethod
    def _process_image(cls, raw: bytes) -> List[Dict[str, Any]]:
        if len(raw) > cls.MAX_IMAGE_SIZE_MB * 1024 * 1024:
            raise ValueError("Image too large")
        img = Image.open(io.BytesIO(raw)).convert("RGB")
        if img.width > cls.MAX_IMAGE_DIM or img.height > cls.MAX_IMAGE_DIM:
            img.thumbnail((cls.MAX_IMAGE_DIM, cls.MAX_IMAGE_DIM), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=85)
        return [{"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{base64.b64encode(buf.getvalue()).decode()}"}}]

    @classmethod
    def _process_text(cls, raw: bytes, filename: str) -> Dict[str, Any]:
        text = raw.decode("utf-8", errors="replace")
        if len(text) > cls.MAX_TEXT_CHARS:
            text = text[:cls.MAX_TEXT_CHARS] + "\n... (内容已截断)"
        return {"type": "text", "text": f"【附件 `{filename}`】\n{text}"}