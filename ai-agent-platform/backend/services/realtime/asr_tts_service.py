# backend/services/realtime/asr_tts_service.py
import base64
import io
import wave
import httpx
import asyncio
from typing import AsyncGenerator, Optional, Dict, Any
from backend.core.logger import logger
from backend.core.config_cache import ConfigCache

class ASRService:
    """
    语音识别服务（硅基流动 / OpenAI 兼容）
    支持：音频字节流转录，自动适配 API Key 配置
    """
    @staticmethod
    async def transcribe(audio_bytes: bytes, api_key: Optional[str] = None, language: str = "zh") -> str:
        try:
            # 1. 封装为 WAV (硅基流动 Whisper 偏好)
            wav_buf = io.BytesIO()
            with wave.open(wav_buf, 'wb') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(24000)
                wf.writeframes(audio_bytes)
            wav_buf.seek(0)

            # 2. 获取配置
            if not api_key:
                cfg = await ConfigCache().get_model_by_name("whisper-large-v3")
                api_key = cfg.get("api_key") if cfg else None
            if not api_key:
                # 降级：模拟识别 (开发环境)
                await asyncio.sleep(0.2)
                return "【开发模式】已接收音频，请配置 ASR API Key 启用真实识别"

            # 3. 调用 API
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    "https://api.siliconflow.cn/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    files={"file": ("audio.wav", wav_buf, "audio/wav")},
                    data={"model": "FunAudioLLM/SenseVoiceSmall", "language": language}
                )
                resp.raise_for_status()
                return resp.json().get("text", "")
        except Exception as e:
            logger.error("ASR Transcription failed", error=str(e))
            raise

class TTSService:
    """
    语音合成服务（硅基流动 CosyVoice / OpenAI 兼容）
    支持：文本转音频流，分块 Base64 推送
    """
    @staticmethod
    async def synthesize_stream(text: str, api_key: Optional[str] = None, voice: str = "female_zh") -> AsyncGenerator[str, None]:
        try:
            if not api_key:
                cfg = await ConfigCache().get_model_by_name("cosyvoice-300m")
                api_key = cfg.get("api_key") if cfg else None
            if not api_key:
                # 降级：模拟 TTS 流
                for chunk in ["sim_audio_1", "sim_audio_2", "sim_audio_3"]:
                    yield base64.b64encode(b'\x00' * 2048).decode('utf-8')
                    await asyncio.sleep(0.1)
                return

            # 调用 TTS API
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    "https://api.siliconflow.cn/v1/audio/speech",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": "FunAudioLLM/CosyVoice-300M",
                        "input": text,
                        "voice": voice,
                        "response_format": "mp3"
                    }
                )
                resp.raise_for_status()
                audio_bytes = resp.content
                
                # 分块 Base64 推送
                chunk_size = 4096
                for i in range(0, len(audio_bytes), chunk_size):
                    yield base64.b64encode(audio_bytes[i:i+chunk_size]).decode('utf-8')
                    await asyncio.sleep(0.02) # 控制流控节奏
        except Exception as e:
            logger.error("TTS Synthesis failed", error=str(e))
            raise