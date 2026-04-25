# backend/services/rag_service.py
import os
import uuid
from typing import List, Dict, Any, Optional
from langchain_chroma import Chroma
from langchain_core.documents import Document as LCDocument
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy import select
from backend.core.logger import logger
from backend.core.config_cache import ConfigCache
from backend.core.database import AsyncSessionLocal
from backend.services.rag.siliconflow_embedding import SiliconFlowEmbeddings
from backend.services.rag.siliconflow_reranker import SiliconFlowReranker
from backend.models.schemas import KnowledgeBase as KBModel

class RAGService:
    """
    RAG 服务封装层（LangChain + 硅基流动适配）
    基于 LangChain Chroma，支持动态配置加载与分段策略
    """
    _instances: Dict[str, Any] = {}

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
        kb_id = str(uuid.uuid4())
        persist_path = persist_path or f"./data/vector_store/{kb_id}"
        os.makedirs(persist_path, exist_ok=True)
        
        embed_cfg = await ConfigCache().get_model_by_id(embed_model_id) if embed_model_id else None
        if not embed_cfg:
            raise ValueError(f"Embedding model config not found: {embed_model_id}")
        
        embedding = SiliconFlowEmbeddings(
            model_name=embed_cfg["model_name"],
            api_key=embed_cfg["api_key"],
            base_url=embed_cfg["base_url"],
            embedding_dim=1024
        )
        
        if vector_db_type == "chroma":
            vector_store = Chroma(
                collection_name=kb_id,
                persist_directory=persist_path,
                embedding_function=embedding
            )
        elif vector_db_type == "qdrant":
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
        
        cls._instances[kb_id] = vector_store
        logger.info("KnowledgeBase created", kb_id=kb_id, name=name, db_type=vector_db_type)
        return kb_id

    @classmethod
    async def load_knowledge_base(cls, kb_id: str) -> Optional[Any]:
        if kb_id in cls._instances:
            return cls._instances[kb_id]
        
        persist_path = f"./data/vector_store/{kb_id}"
        if not os.path.exists(persist_path):
            logger.error("KB persist path not found", kb_id=kb_id)
            return None
        
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(KBModel).where(KBModel.id == int(kb_id)))
            kb_cfg = result.scalar_one_or_none()
            if not kb_cfg or not kb_cfg.embed_model_id:
                logger.error("KB embed_model_id missing", kb_id=kb_id)
                return None
            embed_cfg = await ConfigCache().get_model_by_id(kb_cfg.embed_model_id)
        
        if not embed_cfg:
            return None

        embedding = SiliconFlowEmbeddings(
            model_name=embed_cfg["model_name"],
            api_key=embed_cfg["api_key"],
            base_url=embed_cfg["base_url"],
            embedding_dim=1024
        )
        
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
        chunk_size: int = 800,
        chunk_overlap: int = 150,
        metadata_list: Optional[List[Dict]] = None
    ) -> bool:
        vector_store = await cls.load_knowledge_base(kb_id)
        if not vector_store:
            return False
        
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size, 
            chunk_overlap=chunk_overlap
        )
        
        langchain_docs = []
        for file_path in file_paths:
            try:
                content = cls._read_file(file_path)
                if not content.strip():
                    logger.warning("Empty content", file=file_path)
                    continue
                chunks = splitter.split_text(content)
                for i, chunk in enumerate(chunks):
                    langchain_docs.append(LCDocument(
                        page_content=chunk,
                        metadata={
                            "source": os.path.basename(file_path),
                            "chunk_index": i,
                            "kb_id": kb_id,
                            **(metadata_list[0] if metadata_list else {})
                        }
                    ))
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
        """读取文件内容，支持 txt, md, pdf, docx, pptx, epub"""
        ext = os.path.splitext(file_path)[1].lower()
        
        # 纯文本文件
        if ext in [".txt", ".md"]:
            with open(file_path, "r", encoding="utf-8") as f:
                return f.read()
        
        # PDF 文件
        elif ext == ".pdf":
            try:
                import PyPDF2
                reader = PyPDF2.PdfReader(file_path)
                return "\n".join(page.extract_text() or "" for page in reader.pages)
            except ImportError:
                logger.warning("PyPDF2 not installed, PDF parsing disabled")
                return ""
            except Exception as e:
                logger.error("PDF parse error", file=file_path, error=str(e))
                return ""
        
        # Word 文档 (.docx)
        elif ext == ".docx":
            try:
                from docx import Document
                doc = Document(file_path)
                return "\n".join(para.text for para in doc.paragraphs)
            except ImportError:
                logger.warning("python-docx not installed, DOCX parsing disabled")
                return ""
            except Exception as e:
                logger.error("DOCX parse error", file=file_path, error=str(e))
                return ""
        
        # PowerPoint 文档 (.pptx)
        elif ext == ".pptx":
            try:
                from pptx import Presentation
                prs = Presentation(file_path)
                text_runs = []
                for slide in prs.slides:
                    for shape in slide.shapes:
                        if hasattr(shape, "text"):
                            text_runs.append(shape.text)
                return "\n".join(text_runs)
            except ImportError:
                logger.warning("python-pptx not installed, PPTX parsing disabled")
                return ""
            except Exception as e:
                logger.error("PPTX parse error", file=file_path, error=str(e))
                return ""
        
        # EPUB 电子书
        elif ext == ".epub":
            try:
                import ebooklib
                from ebooklib import epub
                book = epub.read_epub(file_path)
                texts = []
                for item in book.get_items():
                    if item.get_type() == ebooklib.ITEM_DOCUMENT:
                        # 使用 BeautifulSoup 提取纯文本
                        try:
                            from bs4 import BeautifulSoup
                            soup = BeautifulSoup(item.get_body_content(), 'html.parser')
                            texts.append(soup.get_text())
                        except ImportError:
                            # 降级：简单移除 HTML 标签
                            import re
                            content = item.get_body_content().decode('utf-8', errors='ignore')
                            text = re.sub(r'<[^>]+>', ' ', content)
                            texts.append(text)
                return "\n".join(texts)
            except ImportError:
                logger.warning("ebooklib or BeautifulSoup not installed, EPUB parsing disabled")
                return ""
            except Exception as e:
                logger.error("EPUB parse error", file=file_path, error=str(e))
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
        vector_store = await cls.load_knowledge_base(kb_id)
        if not vector_store:
            return []
        
        raw_docs = vector_store.similarity_search_with_relevance_scores(query, k=top_k * 2)
        if not raw_docs:
            return []
        
        filtered = [
            {"doc": doc, "score": score}
            for doc, score in raw_docs
            if 0 <= score <= 1 and score >= threshold
        ]
        
        if enable_rerank and rerank_model_id:
            rerank_cfg = await ConfigCache().get_model_by_id(rerank_model_id)
            if rerank_cfg: 
                reranker = SiliconFlowReranker(
                    model_name=rerank_cfg["model_name"],
                    api_key=rerank_cfg["api_key"],
                    base_url=rerank_cfg["base_url"]
                )
                lc_docs = [f["doc"] for f in filtered]
                reranked = reranker.rerank(query, lc_docs)
                return [
                    {
                        "content": doc.page_content,
                        "metadata": doc.metadata,
                        "score": doc.metadata.get("rerank_score", 0.0),
                        "source": doc.metadata.get("source", "unknown")
                    }
                    for doc in reranked[:top_k]
                ]
        
        return [
            {
                "content": f["doc"].page_content,
                "metadata": f["doc"].metadata,
                "score": f["score"],
                "source": f["doc"].metadata.get("source", "unknown")
            }
            for f in filtered[:top_k]
        ]

    @classmethod
    def invalidate_cache(cls, kb_id: str):
        cls._instances.pop(kb_id, None)
        logger.info("KB cache invalidated", kb_id=kb_id)