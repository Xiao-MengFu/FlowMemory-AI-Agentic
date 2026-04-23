# backend/services/realtime/asr_tts_service.py
import base64
import asyncio
from typing import AsyncGenerator, Optional, Dict, Any
from backend.core.logger import logger
from backend.core.config_cache import ConfigCache

class ASRService:
    """
    语音识别服务（流式）
    支持硅基流动 Whisper / OpenAI Whisper API
    """
    @classmethod
    async def transcribe_stream(
        cls,
        audio_chunks: AsyncGenerator[bytes, None],
        model_name: str = "siliconflow/whisper-large-v3",
        api_key: Optional[str] = None,
        language: str = "zh"
    ) -> AsyncGenerator[str, None]:
        """
        流式语音转文本
        :yield: 增量识别结果（部分文本）
        """
        # 🔹 占位实现：实际应集成硅基流动 WebSocket API
        # 此处模拟：累积音频 → 每 200ms 返回一次中间结果
        buffer = bytearray()
        partial_interval = 0.2  # 200ms
        
        async for chunk in audio_chunks:
            buffer.extend(chunk)
            # 模拟：每累积 16KB 音频返回一次部分结果
            if len(buffer) >= 16 * 1024:
                # 模拟识别结果（实际应调用 ASR API）
                partial_text = await cls._mock_recognition(buffer[:8*1024], language)
                yield partial_text
                buffer = buffer[8*1024:]  # 保留剩余
        
        # 最终识别
        if buffer:
            final_text = await cls._mock_recognition(buffer, language)
            yield final_text

    @classmethod
    async def _mock_recognition(cls, audio_bytes: bytes, language: str) -> str:
        """模拟语音识别（开发测试用）"""
        await asyncio.sleep(0.1)  # 模拟网络延迟
        import random
        demos_zh = ["今天天气怎么样？", "帮我写一段 Python 代码", "解释一下什么是大模型", "讲个笑话"]
        demos_en = ["What's the weather today?", "Write a Python function", "Explain large language models", "Tell me a joke"]
        return random.choice(demos_zh if language == "zh" else demos_en)


class TTSService:
    """
    语音合成服务（流式）
    支持硅基流动 CosyVoice / OpenAI TTS
    """
    @classmethod
    async def synthesize_stream(
        cls,
        text: str,
        model_name: str = "siliconflow/cosyvoice-300m",
        api_key: Optional[str] = None,
        voice: str = "female_zh",
        sample_rate: int = 24000
    ) -> AsyncGenerator[bytes, None]:
        """
        流式文本转语音
        :yield: PCM 音频块 (base64 编码)
        """
        # 🔹 占位实现：实际应集成硅基流动 TTS WebSocket API
        # 此处模拟：按句子分块合成
        sentences = [s.strip() for s in text.replace("。", "。|").replace("！", "！|").replace("？", "？|").split("|") if s.strip()]
        
        for i, sentence in enumerate(sentences):
            if not sentence:
                continue
            # 模拟合成延迟
            await asyncio.sleep(0.3)
            # 模拟生成 24kHz PCM 音频块（实际应调用 TTS API）
            audio_chunk = await cls._mock_synthesis(sentence, sample_rate)
            # 返回 base64 编码的音频块（前端可直接播放）
            yield base64.b64encode(audio_chunk).decode('utf-8')
            
            # 句子间短暂停顿
            if i < len(sentences) - 1:
                await asyncio.sleep(0.1)

    @classmethod
    async def _mock_synthesis(cls, text: str, sample_rate: int) -> bytes:
        """模拟 TTS 合成：生成静音音频块（开发测试用）"""
        # 生成 0.5 秒的静音 PCM (24kHz, 16bit, mono)
        duration = 0.5
        samples = int(sample_rate * duration)
        # 16-bit PCM: 2 bytes per sample
        return b'\x00\x00' * samples