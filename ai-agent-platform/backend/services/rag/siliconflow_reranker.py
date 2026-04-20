# backend/services/rag/siliconflow_reranker.py
import requests
from typing import List, Dict, Any, Optional
from agentscope.rag import Document
from backend.core.logger import logger

class SiliconFlowReranker:
    """
    硅基流动 Rerank 适配器
    独立实现，与 AgentScope RAG 流水线解耦，按需调用
    """
    def __init__(
        self,
        model_name: str = "BAAI/bge-reranker-v2-m3",
        api_key: str = None,
        base_url: str = "https://api.siliconflow.cn/v1/rerank",
        timeout: int = 30
    ):
        self.model_name = model_name
        self.api_key = api_key
        self.api_url = f"{base_url.rstrip('/')}/rerank"
        self.timeout = timeout
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        logger.info("SiliconFlowReranker initialized", model=model_name)

    def rerank(self, query: str, documents: List[Any]) -> List[Any]:
        """
        重排文档列表
        :param documents: List[langchain_core.documents.Document] 或兼容对象
        :return: List[Document] with metadata['rerank_score']
        """
        if not documents:
            return []
        
        # 提取文档内容（兼容 langchain Document）
        doc_texts = [doc.page_content if hasattr(doc, "page_content") else str(doc) for doc in documents]
        
        payload = {
            "model": self.model_name,
            "query": query,
            "documents": doc_texts,
            "top_n": top_n or len(documents),
            "return_documents": False  # 仅返回分数，不返回原文
        }
        
        try:
            response = requests.post(
                self.api_url,
                headers=self.headers,
                json=payload,
                timeout=self.timeout
            )
            response.raise_for_status()
            result = response.json()
            
            # 解析结果：results = [{"index": 0, "relevance_score": 0.95}, ...]
            reranked_docs = []
            for item in result.get("results", []):
                idx = item["index"]
                if 0 <= idx < len(documents):
                    doc = documents[idx]
                    # 确保元数据字典存在
                    if not hasattr(doc, "metadata") or doc.metadata is None:
                        doc.metadata = {}
                    doc.metadata["rerank_score"] = item["relevance_score"]
                    reranked_docs.append(doc)
            
            return reranked_docs
            
        except Exception as e:
            logger.error("Rerank failed", query=query, error=str(e))
            # 降级：返回原始顺序 + 默认分数
            return [
                {"doc": doc, "score": 0.5, "index": i}
                for i, doc in enumerate(documents)
            ]