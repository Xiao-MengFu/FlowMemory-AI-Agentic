# backend/services/rag_service.py
import os
import uuid
import asyncio
from typing import List, Dict, Any, Optional
from langchain_chroma import Chroma
from langchain_core.documents import Document as LCDocument
from backend.core.logger import logger
from backend.core.config_cache import ConfigCache
from backend.services.rag.siliconflow_embedding import SiliconFlowEmbeddings
from backend.services.rag.siliconflow_reranker import SiliconFlowReranker
from backend.services.rag.chroma_adapter import ChromaAdapter  # 自定义适配器（若需支持 Chroma）
from backend.models.schemas import KnowledgeBase as KBModel

class RAGService:
    """
    RAG 服务封装层（LangChain + 硅基流动适配）
    基于 LangChain Chroma + 自定义向量存储接口
    """
    _instances: Dict[str, Chroma] = {}

    @classmethod
    async def create_knowledge_base(
        cls,
        name: str,
        description: str = "",
        vector_db_type: str = "chroma",
        persist_path: str = None,
        chunk_size: int = 800,
        chunk_overlap: int = 150,
        embed_model_id: int = None,
        rerank_model_id: int = None,
        top_k: int = 5,
        threshold: float = 0.65
    ) -> str:
        """创建知识库（返回 kb_id）"""
        kb_id = str(uuid.uuid4())
        persist_path = persist_path or f"./data/vector_store/{kb_id}"
        os.makedirs(persist_path, exist_ok=True)
        
        # 加载嵌入模型配置
        embed_cfg = await ConfigCache().get_model_by_id(embed_model_id) if embed_model_id else None
        if not embed_cfg:
            raise ValueError(f"Embedding model config not found: {embed_model_id}")
        
        # 初始化硅基流动嵌入适配器
        embedding = SiliconFlowEmbeddings(
            model_name=embed_cfg["model_name"],
            api_key=embed_cfg["api_key"],
            base_url=embed_cfg["base_url"],
            embedding_dim=1024
        )
        
        # 创建向量存储
        if vector_db_type == "chroma":
            vector_store = Chroma(
                collection_name=kb_id,
                persist_directory=persist_path,
                embedding_function=embedding
            )
        elif vector_db_type == "qdrant":
            # 预留 Qdrant 支持（需安装 langchain-qdrant）
            from langchain_qdrant import Qdrant
            from qdrant_client import QdrantClient
            client = QdrantClient(path=persist_path)
            vector_store = Qdrant(
                client=client,
                collection_name=kb_id,
                embeddings=embedding
            )
        else:
            raise ValueError(f"Unsupported vector_db_type: {vector_db_type}")
        
        # 缓存实例
        cls._instances[kb_id] = vector_store
        logger.info("KnowledgeBase created", kb_id=kb_id, name=name, db_type=vector_db_type)
        return kb_id

    @classmethod
    async def load_knowledge_base(cls, kb_id: str) -> Optional[Chroma]:
        """加载已有知识库"""
        if kb_id in cls._instances:
            return cls._instances[kb_id]
        
        persist_path = f"./data/vector_store/{kb_id}"
        if not os.path.exists(persist_path):
            logger.error("KB persist path not found", kb_id=kb_id)
            return None
        
        # 重新初始化嵌入 + 存储
        embed_cfg = {"model_name": "BAAI/bge-m3", "api_key": "", "base_url": "https://api.siliconflow.cn/v1"}
        embedding = SiliconFlowEmbeddings(**embed_cfg)
        
        vector_store = Chroma(
            collection_name=kb_id,
            persist_directory=persist_path,
            embedding_function=embedding
        )
        cls._instances[kb_id] = vector_store
        logger.info("KnowledgeBase loaded", kb_id=kb_id)
        return vector_store

    @classmethod
    async def add_documents(
        cls,
        kb_id: str,
        file_paths: List[str],
        metadata_list: Optional[List[Dict]] = None
    ) -> bool:
        """添加文档到知识库"""
        vector_store = await cls.load_knowledge_base(kb_id)
        if not vector_store:
            return False
        
        from langchain_text_splitters import RecursiveCharacterTextSplitter
        splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=150)
        
        langchain_docs = []
        for file_path in file_paths:
            try:
                content = cls._read_file(file_path)
                chunks = splitter.split_text(content)
                for i, chunk in enumerate(chunks):
                    doc = LCDocument(
                        page_content=chunk,
                        metadata={
                            "source": os.path.basename(file_path),
                            "chunk_index": i,
                            "kb_id": kb_id
                        }
                    )
                    langchain_docs.append(doc)
            except Exception as e:
                logger.error("Read file failed", file=file_path, error=str(e))
        
        if langchain_docs:
            try:
                vector_store.add_documents(langchain_docs)
                logger.info("Documents added", kb_id=kb_id, count=len(langchain_docs))
                return True
            except Exception as e:
                logger.error("Add documents failed", error=str(e))
                return False
        return False

    @classmethod
    def _read_file(cls, file_path: str) -> str:
        """读取文件内容（支持 txt/md/pdf）"""
        ext = os.path.splitext(file_path)[1].lower()
        if ext in [".txt", ".md"]:
            with open(file_path, "r", encoding="utf-8") as f:
                return f.read()
        elif ext == ".pdf":
            try:
                import PyPDF2
                reader = PyPDF2.PdfReader(file_path)
                return "\n".join(page.extract_text() or "" for page in reader.pages)
            except ImportError:
                logger.warning("PyPDF2 not installed, skip PDF parsing")
                return ""
        else:
            logger.warning(f"Unsupported file type: {ext}")
            return ""

    @classmethod
    async def search(
        cls,
        kb_id: str,
        query: str,
        top_k: int = 5,
        threshold: float = 0.65,
        rerank_model_id: int = None,
        enable_rerank: bool = True
    ) -> List[Dict[str, Any]]:
        """检索 + (可选) 重排"""
        vector_store = await cls.load_knowledge_base(kb_id)
        if not vector_store:
            return []
        
        # 1. 向量检索（获取 top_k*2 用于重排）
        raw_docs = vector_store.similarity_search_with_relevance_scores(query, k=top_k * 2)
        if not raw_docs:
            return []
        
        # 2. 过滤阈值 + 转换格式
        filtered = [
            {"doc": doc, "score": score}
            for doc, score in raw_docs
            if 0 <= score <= 1 and score >= threshold
        ]
        
        # 3. 重排（如果启用）
        if enable_rerank and rerank_model_id:
            rerank_cfg = await ConfigCache().get_model_by_id(rerank_model_id)
            if rerank_cfg:
                reranker = SiliconFlowReranker(
                    model_name=rerank_cfg["model_name"],
                    api_key=rerank_cfg["api_key"],
                    base_url=rerank_cfg["base_url"]
                )
                # 转换为 langchain Document 列表
                lc_docs = [f["doc"] for f in filtered]
                reranked = reranker.rerank(query, lc_docs)
                results = [
                    {
                        "content": doc.page_content,
                        "metadata": doc.metadata,
                        "score": doc.metadata.get("rerank_score", 0.0),
                        "source": doc.metadata.get("source", "unknown")
                    }
                    for doc in reranked[:top_k]
                ]
                logger.debug("Rerank applied", kb_id=kb_id, results=len(results))
                return results
        
        # 4. 无重排：直接返回 top_k
        results = [
            {
                "content": f["doc"].page_content,
                "metadata": f["doc"].metadata,
                "score": f["score"],
                "source": f["doc"].metadata.get("source", "unknown")
            }
            for f in filtered[:top_k]
        ]
        logger.debug("Search completed", kb_id=kb_id, results=len(results))
        return results

    @classmethod
    def invalidate_cache(cls, kb_id: str):
        """失效知识库缓存"""
        cls._instances.pop(kb_id, None)
        logger.info("KB cache invalidated", kb_id=kb_id)