# backend/services/rag/siliconflow_embedding.py
from typing import List, Optional
from langchain_core.embeddings import Embeddings
import requests
from backend.core.logger import logger

class SiliconFlowEmbeddings(Embeddings):
    """
    硅基流动 Embedding 适配器（兼容 LangChain Embeddings 接口）
    支持 BAAI/bge-m3 等模型，返回 1024 维向量
    """
    def __init__(
        self,
        model_name: str = "BAAI/bge-m3",
        api_key: Optional[str] = None,
        base_url: str = "https://api.siliconflow.cn/v1",
        embedding_dim: int = 1024,
        timeout: int = 30
    ):
        self.model_name = model_name
        self.api_key = api_key
        self.api_url = f"{base_url.rstrip('/')}/embeddings"
        self.embedding_dim = embedding_dim
        self.timeout = timeout
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        logger.info("SiliconFlowEmbeddings initialized", model=model_name, dim=embedding_dim)

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """批量嵌入文档"""
        if not texts:
            return []
        
        payload = {
            "model": self.model_name,
            "input": texts,
            "encoding_format": "float"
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
            
            # 解析返回的 embeddings
            embeddings = [item["embedding"] for item in result.get("data", [])]
            
            # 维度校验（降级处理）
            if embeddings and len(embeddings[0]) != self.embedding_dim:
                logger.warning(
                    "Embedding dimension mismatch",
                    expected=self.embedding_dim,
                    actual=len(embeddings[0])
                )
            
            return embeddings
            
        except Exception as e:
            logger.error("Embed documents failed", count=len(texts), error=str(e))
            # 降级：返回零向量
            return [[0.0] * self.embedding_dim for _ in texts]

    def embed_query(self, text: str) -> List[float]:
        """嵌入单个查询"""
        result = self.embed_documents([text])
        return result[0] if result else [0.0] * self.embedding_dim