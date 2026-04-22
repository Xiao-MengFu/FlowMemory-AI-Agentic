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
    负责：文件类型识别、图片压缩转 Base64、纯文本提取、
    构建 AgentScope 兼容的 Msg content 块列表
    """
    SUPPORTED_IMAGE_EXTS = {"png", "jpg", "jpeg", "gif", "webp"}
    SUPPORTED_TEXT_EXTS = {"txt", "md", "csv"}
    # ✅ 4A 策略：视频处理预留接口
    SUPPORTED_VIDEO_EXTS = {"mp4", "mov", "avi", "webm", "mkv"}
    
    MAX_IMAGE_DIM = 2048
    MAX_IMAGE_SIZE_MB = 10

    @classmethod
    async def process_uploads(
        cls,
        files: List[UploadFile],
        user_text: Optional[str] = None
    ) -> List[Dict[str, Any]]:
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
                    # ✅ 5A 策略：仅处理纯文本，复杂文档交由 RAG 模块统一解析
                    content_blocks.append(cls._process_text_file(file_data, file.filename))
                elif ext in cls.SUPPORTED_VIDEO_EXTS:
                    # ✅ 4A 策略：视频暂不支持，返回友好提示
                    content_blocks.append({
                        "type": "text",
                        "text": f"⚠️ 视频附件 `{file.filename}` 暂不支持直接解析。建议提取关键帧转为图片，或转为文本/字幕描述后上传。"
                    })
                    logger.warning(f"Video file skipped (not supported yet): {file.filename}")
                else:
                    logger.warning(f"Unsupported file type: {ext}, filename: {file.filename}")
                    content_blocks.append({
                        "type": "text",
                        "text": f"⚠️ 文件 `{file.filename}` 格式暂不支持，已跳过。"
                    })
            except Exception as e:
                logger.error(f"Failed to process file {file.filename}: {e}")
                content_blocks.append({
                    "type": "text",
                    "text": f"⚠️ 文件 `{file.filename}` 解析失败: {str(e)}"
                })

        # 兜底：确保至少有一个文本块
        if not content_blocks:
            content_blocks.append({"type": "text", "text": ""})

        return content_blocks

    @classmethod
    def _process_image(cls, raw_bytes: bytes) -> List[Dict[str, Any]]:
        """压缩图片并转换为 data URI base64 块"""
        if len(raw_bytes) > cls.MAX_IMAGE_SIZE_MB * 1024 * 1024:
            raise ValueError(f"Image size exceeds {cls.MAX_IMAGE_SIZE_MB}MB limit")

        img = Image.open(io.BytesIO(raw_bytes))
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")

        if img.width > cls.MAX_IMAGE_DIM or img.height > cls.MAX_IMAGE_DIM:
            img.thumbnail((cls.MAX_IMAGE_DIM, cls.MAX_IMAGE_DIM), Image.Resampling.LANCZOS)

        buffer = io.BytesIO()
        # ✅ 修复：移除 format 关键字空格
        img.save(buffer, format="JPEG", quality=85)
        b64_str = base64.b64encode(buffer.getvalue()).decode("utf-8")

        return [{
            "type": "image_url",
            # ✅ 修复：移除 f-string 末尾多余空格
            "image_url": {"url": f"data:image/jpeg;base64,{b64_str}"}
        }]

    @classmethod
    def _process_text_file(cls, raw_bytes: bytes, filename: str) -> Dict[str, Any]:
        """提取纯文本文件内容"""
        try:
            text = raw_bytes.decode("utf-8", errors="replace")
            # 防 Token 爆炸：超长文本自动截断，提示走 RAG
            max_len = 4000
            if len(text) > max_len:
                text = text[:max_len] + f"\n\n... (附件过长，已截取前 {max_len} 字，完整内容请通过 RAG 知识库检索)"
            return {
                "type": "text",
                "text": f"【附件 `{filename}` 内容】\n{text}"
            }
        except Exception as e:
            return {
                "type": "text",
                "text": f"【附件 `{filename}` 读取失败】\n{str(e)}"
            }