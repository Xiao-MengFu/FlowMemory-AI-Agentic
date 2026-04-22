# backend/api/endpoints/knowledge.py
import os
import time
from typing import Optional, List
from pydantic import BaseModel, Field
from sqlalchemy import func
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.api.deps import get_db
from backend.core.logger import logger
from backend.models.schemas import KnowledgeBase as KBModel
from backend.models.pydantic_schemas import ModelResponse, ModelListResponse
from backend.services.rag_service import RAGService

router = APIRouter(prefix="/knowledge", tags=["RAG 知识库"])

class KBCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    vector_db_type: str = Field(default="chroma", pattern="^(chroma|qdrant)$")
    embed_model_id: int = Field(..., description="嵌入模型配置 ID")
    rerank_model_id: Optional[int] = Field(None, description="重排模型配置 ID")
    chunk_size: int = Field(default=800, ge=100, le=2000)
    chunk_overlap: int = Field(default=150, ge=0, le=500)
    top_k: int = Field(default=5, ge=1, le=20)
    threshold: float = Field(default=0.65, ge=0.0, le=1.0)

@router.post("", response_model=ModelResponse, status_code=201, summary="创建知识库")
async def create_knowledge_base(
    kb_in: KBCreate,
    db: AsyncSession = Depends(get_db)
):
    try:
        result = await db.execute(select(KBModel).where(KBModel.name == kb_in.name))
        if result.scalar_one_or_none():
            # ✅ 修复：统一使用 detail 字典
            raise HTTPException(status_code=400, detail={"field": "name", "suggestion": "知识库名称已存在"})
        
        kb_id = await RAGService.create_knowledge_base(
            name=kb_in.name,
            description=kb_in.description,
            vector_db_type=kb_in.vector_db_type,
            embed_model_id=kb_in.embed_model_id,
            rerank_model_id=kb_in.rerank_model_id,
            chunk_size=kb_in.chunk_size,
            chunk_overlap=kb_in.chunk_overlap,
            top_k=kb_in.top_k,
            threshold=kb_in.threshold
        )
        
        db_kb = KBModel(
            name=kb_in.name,
            description=kb_in.description,
            vector_db_type=kb_in.vector_db_type,
            embed_model_id=kb_in.embed_model_id,
            rerank_model_id=kb_in.rerank_model_id,
            chunk_strategy="fixed",
            chunk_size=kb_in.chunk_size,
            overlap=kb_in.chunk_overlap,
            top_k=kb_in.top_k,
            threshold=kb_in.threshold,
            vectorize_flow="precompute",
            persist_path=f"./data/vector_store/{kb_id}"
        )
        db.add(db_kb)
        await db.commit()
        await db.refresh(db_kb)
        
        logger.info("KnowledgeBase created", kb_id=kb_id, name=kb_in.name)
        return ModelResponse(
            code=20001,
            message="知识库已创建",
            data={"id": db_kb.id, "name": db_kb.name, "vector_db": kb_in.vector_db_type}
        )
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error("Create KB failed", error=str(e))
        raise HTTPException(status_code=500, detail="创建知识库失败")

@router.get("", response_model=ModelListResponse, summary="获取知识库列表")
async def list_knowledge_bases(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db)
):
    try:
        offset = (page - 1) * page_size
        result = await db.execute(
            select(KBModel)
            .order_by(KBModel.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
        kbs = result.scalars().all()
        count_result = await db.execute(select(func.count(KBModel.id)))
        total = count_result.scalar()
        return ModelListResponse(
            data=[
                {
                    "id": kb.id,
                    "name": kb.name,
                    "description": kb.description,
                    "vector_db_type": kb.vector_db_type,
                    "doc_count": 0,
                    "created_at": kb.created_at.isoformat() if kb.created_at else None
                }
                for kb in kbs
            ],
            total=total
        )
    except Exception as e:
        logger.error("List KBs failed", error=str(e))
        raise HTTPException(status_code=500, detail="获取知识库列表失败")

@router.post("/{kb_id}/upload", response_model=ModelResponse, summary="上传文档到知识库")
async def upload_documents(
    kb_id: int,
    files: List[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db)
):
    try:
        result = await db.execute(select(KBModel).where(KBModel.id == kb_id))
        kb_cfg = result.scalar_one_or_none()
        if not kb_cfg:
            raise HTTPException(status_code=404, detail={"field": "kb_id", "suggestion": "知识库不存在"})
        
        temp_dir = f"./data/uploads/{kb_id}_{int(time.time())}"
        os.makedirs(temp_dir, exist_ok=True)
        file_paths = []
        for file in files:
            file_path = os.path.join(temp_dir, file.filename)
            with open(file_path, "wb") as f:
                f.write(await file.read())
            file_paths.append(file_path)
        
        # ✅ 修复：传入 KB 配置的分段策略
        success = await RAGService.add_documents(
            kb_id=str(kb_cfg.id),
            file_paths=file_paths,
            chunk_size=kb_cfg.chunk_size,
            chunk_overlap=kb_cfg.overlap,
            metadata_list=[{"source": f.filename, "upload_time": time.time()} for f in files]
        )
        
        if not success:
            raise HTTPException(status_code=400, detail="文档处理失败，请检查文件格式")
        
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)
        
        logger.info("Documents uploaded", kb_id=kb_id, count=len(files))
        return ModelResponse(code=20001, message=f"成功添加 {len(files)} 个文档", data={"kb_id": kb_id, "uploaded": len(files)})
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Upload failed", kb_id=kb_id, error=str(e))
        raise HTTPException(status_code=500, detail="文档上传失败")

@router.post("/{kb_id}/search", response_model=ModelResponse, summary="检索测试")
async def search_knowledge_base(
    kb_id: int,
    query: str = Form(...),
    top_k: int = Form(5, ge=1, le=20),
    threshold: float = Form(0.65, ge=0.0, le=1.0),
    enable_rerank: bool = Form(True),
    db: AsyncSession = Depends(get_db)
):
    try:
        result = await db.execute(select(KBModel).where(KBModel.id == kb_id))
        kb_cfg = result.scalar_one_or_none()
        if not kb_cfg:
            raise HTTPException(status_code=404, detail={"field": "kb_id", "suggestion": "知识库不存在"})
        
        results = await RAGService.search(
            kb_id=str(kb_cfg.id),
            query=query,
            top_k=top_k,
            threshold=threshold,
            rerank_model_id=kb_cfg.rerank_model_id,
            enable_rerank=enable_rerank
        )
        
        cited_results = []
        for i, item in enumerate(results, 1):
            cited_results.append({
                "index": i,
                "content": item["content"][:500] + "..." if len(item["content"]) > 500 else item["content"],
                "score": round(item["score"], 3),
                "source": item["source"],
                "metadata": item["metadata"]
            })
        
        logger.debug("Search completed", kb_id=kb_id, results=len(cited_results))
        return ModelResponse(
            data={
                "query": query,
                "results": cited_results,
                "rerank_applied": enable_rerank and kb_cfg.rerank_model_id is not None
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Search failed", kb_id=kb_id, error=str(e))
        raise HTTPException(status_code=500, detail="检索失败")

@router.delete("/{kb_id}", response_model=ModelResponse, summary="删除知识库")
async def delete_knowledge_base(
    kb_id: int,
    db: AsyncSession = Depends(get_db)
):
    try:
        result = await db.execute(select(KBModel).where(KBModel.id == kb_id))
        kb_cfg = result.scalar_one_or_none()
        if not kb_cfg:
            raise HTTPException(status_code=404, detail={"field": "kb_id", "suggestion": "知识库不存在"})
        
        persist_path = kb_cfg.persist_path
        if persist_path and os.path.exists(persist_path):
            import shutil
            shutil.rmtree(persist_path, ignore_errors=True)
            logger.info("Vector store deleted", path=persist_path)
        
        RAGService.invalidate_cache(str(kb_cfg.id))
        await db.delete(kb_cfg)
        await db.commit()
        
        logger.info("KnowledgeBase deleted", kb_id=kb_id, name=kb_cfg.name)
        return ModelResponse(code=20001, message="知识库已删除", data={"id": kb_id, "name": kb_cfg.name})
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error("Delete KB failed", kb_id=kb_id, error=str(e))
        raise HTTPException(status_code=500, detail="删除知识库失败")