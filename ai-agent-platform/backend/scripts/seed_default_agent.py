# backend/scripts/seed_default_agent.py
"""
开发环境种子脚本：创建默认智能体配置
使用方法: python -m backend.scripts.seed_default_agent
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from backend.models.schemas import Base, AgentConfig, ModelConfig, ModelType

DATABASE_URL = "sqlite+aiosqlite:///./data/config.db"

async def seed():
    engine = create_async_engine(DATABASE_URL, echo=False)
    AsyncSessionLocal = sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    async with AsyncSessionLocal() as session:
        # 1. 创建默认模型配置（占位，实际需替换为真实 API Key）
        model = ModelConfig(
            name="default-llm",
            type=ModelType.LLM,
            base_url="https://api.example.com/v1",
            api_key="sk-placeholder",
            model_name="gpt-3.5-turbo",
            hyperparams={"temperature": 0.7, "max_tokens": 2048},
            is_default=True
        )
        session.add(model)
        await session.flush()
        
        # 2. 创建默认智能体
        agent = AgentConfig(
            name="Default Assistant",
            config_json={
                "model_id": model.id,
                "sys_prompt": "You are a helpful AI assistant. Answer concisely and accurately.",
                "tool_names": [],
                "memory_strategy": "ring_buffer"
            },
            version=1,
            is_active=True
        )
        session.add(agent)
        await session.commit()
        
        print(f"✅ Seeded: Model(id={model.id}), Agent(id={agent.id})")
        return agent.id

if __name__ == "__main__":
    agent_id = asyncio.run(seed())
    print(f"🎯 Default agent ID: {agent_id}")
    print("💡 Tip: Update the model config with your real API key via /api/models endpoint")