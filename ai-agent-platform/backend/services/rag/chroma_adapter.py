# backend/services/rag/chroma_adapter.py
from typing import List, Optional, Dict, Any
from agentscope.rag._store._store_base import VDBStoreBase
from agentscope.rag._document import Document
from backend.core.logger import logger

class ChromaAdapter(VDBStoreBase):
    """
    Chroma 向量存储适配器（继承 AgentScope VDBStoreBase）
    兼容 AgentScope RAG 流水线，支持异步操作
    """
    def __init__(
        self,
        collection_name: str,
        persist_directory: str,
        embedding_function: Any,  # 兼容 LangChain/SiliconFlow Embeddings
        metadata_filter: Optional[Dict] = None,
        **kwargs
    ):
        try:
            from langchain_chroma import Chroma
            self._client = Chroma(
                collection_name=collection_name,
                persist_directory=persist_directory,
                embedding_function=embedding_function,
                **kwargs
            )
            self.collection_name = collection_name
            self.persist_directory = persist_directory
            logger.info("ChromaAdapter initialized", collection=collection_name)
        except ImportError as e:
            logger.error("ChromaAdapter init failed, please install langchain-chroma", error=str(e))
            raise

    async def add(self, documents: List[Document], **kwargs) -> bool:
        """添加文档到 Chroma"""
        try:
            # 转换 AgentScope Document -> LangChain Document
            lc_docs = []
            for doc in documents:
                content = doc.metadata.get("content", {})
                text = content.get("text", "") if isinstance(content, dict) else str(content)
                from langchain_core.documents import Document as LCDoc
                lc_docs.append(LCDoc(
                    page_content=text,
                    metadata={**doc.metadata, "doc_id": doc.metadata.get("doc_id")}
                ))
            self._client.add_documents(lc_docs)
            logger.debug("Documents added to Chroma", count=len(documents))
            return True
        except Exception as e:
            logger.error("Chroma add failed", error=str(e))
            return False

    async def search(
        self,
        query: str,
        limit: int = 5,
        score_threshold: float = 0.0,
        **kwargs
    ) -> List[Document]:
        """向量相似度检索"""
        try:
            # Chroma 返回 (Document, score) 元组
            results = self._client.similarity_search_with_relevance_scores(
                query, k=limit * 2  # 获取更多用于重排
            )
            
            # 过滤 + 转换回 AgentScope Document
            as_docs = []
            for doc, score in results:
                if score >= score_threshold:
                    as_doc = Document(
                        metadata={
                            "content": {"type": "text", "text": doc.page_content},
                            "doc_id": doc.metadata.get("doc_id"),
                            "chunk_id": doc.metadata.get("chunk_id", 0),
                            "source": doc.metadata.get("source", "unknown")
                        },
                        score=score
                    )
                    as_docs.append(as_doc)
            
            logger.debug("Chroma search completed", results=len(as_docs))
            return as_docs[:limit]
        except Exception as e:
            logger.error("Chroma search failed", error=str(e))
            return []

    async def delete(self, doc_ids: List[str], **kwargs) -> bool:
        """删除文档（按 doc_id）"""
        try:
            self._client.delete(ids=doc_ids)
            logger.debug("Documents deleted from Chroma", ids=doc_ids)
            return True
        except Exception as e:
            logger.error("Chroma delete failed", error=str(e))
            return False

    def get_client(self):
        """返回底层 Chroma 客户端（用于高级操作）"""
        return self._client