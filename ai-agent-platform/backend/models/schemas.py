# backend/models/schemas.py
from sqlalchemy import Column, Integer, String, Float, JSON, Boolean, DateTime, Enum, Date, Index, UniqueConstraint, ForeignKey
from sqlalchemy.orm import DeclarativeBase
import enum
from datetime import datetime

class Base(DeclarativeBase):
    pass

class ModelType(str, enum.Enum):
    LLM = "llm"
    VLM = "vlm"
    MULTIMODAL = "multimodal"
    TEXT_EMBED = "text_embed"
    MULTIMODAL_EMBED = "multimodal_embed"
    RERANK = "rerank"
    TTS = "tts"
    ASR = "asr"
    OCR = "ocr"

class MemoryStrategy(str, enum.Enum):
    RING_BUFFER = "ring_buffer"
    LONG_TERM = "long_term"
    COMPRESSED = "compressed"

class ModelConfig(Base):
    __tablename__ = "model_configs"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), unique=True, nullable=False)
    type = Column(Enum(ModelType), nullable=False)
    base_url = Column(String(500), nullable=False)
    api_key = Column(String(200), nullable=False)
    model_name = Column(String(200), nullable=False)
    hyperparams = Column(JSON, default={"temperature": 0.7, "top_p": 0.9, "max_tokens": 2048})
    is_default = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class KnowledgeBase(Base):
    __tablename__ = "knowledge_bases"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), unique=True, nullable=False)
    description = Column(String(500))
    vector_db_type = Column(String(20), default="chroma")
    embed_model_id = Column(Integer)
    rerank_model_id = Column(Integer)
    chunk_strategy = Column(String(20), default="fixed")
    chunk_size = Column(Integer, default=800)
    overlap = Column(Integer, default=150)
    top_k = Column(Integer, default=5)
    threshold = Column(Float, default=0.65)
    vectorize_flow = Column(String(20), default="precompute")
    persist_path = Column(String(500))
    created_at = Column(DateTime, default=datetime.utcnow)

class AgentConfig(Base):
    __tablename__ = "agent_configs"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), unique=True, nullable=False)
    config_json = Column(JSON, nullable=False)
    version = Column(Integer, default=1)
    is_active = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

class UserMemory(Base):
    __tablename__ = "user_memories"
    id = Column(Integer, primary_key=True, autoincrement=True)
    agent_id = Column(Integer, ForeignKey("agent_configs.id"), nullable=False)
    memory_type = Column(String(20), nullable=False)
    content = Column(String(2000), nullable=False)
    embedding = Column(JSON)
    relevance_score = Column(Float, default=1.0)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_accessed = Column(DateTime)
    
    __table_args__ = (Index('idx_agent_type', 'agent_id', 'memory_type'),)

class ExecutionTrace(Base):
    __tablename__ = "execution_traces"
    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(100), nullable=False)
    agent_id = Column(Integer, ForeignKey("agent_configs.id"))
    step_index = Column(Integer, nullable=False)
    step_type = Column(String(20), nullable=False)
    input_data = Column(JSON)
    output_data = Column(JSON)
    token_usage = Column(JSON)
    latency_ms = Column(Integer)
    timestamp = Column(DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        Index('idx_session_step', 'session_id', 'step_index'),
        Index('idx_timestamp', 'timestamp')
    )

class TokenStat(Base):
    __tablename__ = "token_stats"
    id = Column(Integer, primary_key=True, autoincrement=True)
    agent_id = Column(Integer, ForeignKey("agent_configs.id"))
    stat_date = Column(Date, nullable=False)
    model_name = Column(String(200))
    prompt_tokens = Column(Integer, default=0)
    completion_tokens = Column(Integer, default=0)
    total_tokens = Column(Integer, default=0)
    request_count = Column(Integer, default=0)
    
    __table_args__ = (
        UniqueConstraint('agent_id', 'stat_date', 'model_name', name='uq_agent_date_model'),
        Index('idx_stat_date', 'stat_date')
    )

class SkillConfig(Base):
    __tablename__ = "skill_configs"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), unique=True, nullable=False)
    description = Column(String(500))
    skill_type = Column(String(50), nullable=False)  # "builtin", "python", "shell"
    code = Column(String(5000), nullable=True)       # 自定义 Python 代码
    parameters = Column(JSON, default={})
    tags = Column(JSON, default=[])                  # 标签列表
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (Index('idx_skill_type', 'skill_type'),)