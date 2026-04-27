#!/usr/bin/env python
"""
SumoMemory V2 REST API Server
使用 FastAPI 提供 REST API 接口

Usage:
    python api.py                     # 啟動伺服器 (預設 localhost:8000)
    python api.py --port 8080        # 指定端口
    python api.py --storage /path/to/entities.json  # 指定資料路徑

API Endpoints:
    GET  /entities                   # 列出所有實體
    GET  /entity/<name>              # 取得實體詳情
    POST /entity                      # 建立/更新實體
    POST /record                      # 記錄事件
    POST /search                      # 搜索 (支援 hybrid/semantic/keyword)
    GET  /health                      # 健康檢查
"""

import sys
import os
from pathlib import Path
from typing import Optional, List, Dict, Any

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

# FastAPI setup
try:
    from fastapi import FastAPI, HTTPException
    from fastapi.middleware.cors import CORSMiddleware
    from pydantic import BaseModel, Field
    import uvicorn
except ImportError:
    print("⚠️ 請先安裝依賴: pip install fastapi uvicorn pydantic")
    sys.exit(1)

from entities import EntityManager, SearchResult

# ==================== Pydantic Models ====================

class RecordRequest(BaseModel):
    """記錄事件請求"""
    entity_name: str = Field(..., description="實體名稱")
    event: str = Field(..., description="事件描述")
    layer: str = Field(default="agent", description="層次: user/session/agent")
    storage_path: Optional[str] = Field(None, description="自訂資料路徑")


class UpdateTruthRequest(BaseModel):
    """更新真理請求"""
    entity_name: str = Field(..., description="實體名稱")
    truth: str = Field(..., description="新論述")
    storage_path: Optional[str] = Field(None, description="自訂資料路徑")


class SearchRequest(BaseModel):
    """搜索請求"""
    query: str = Field(..., description="搜索關鍵字")
    method: str = Field(default="hybrid", description="搜索方法: keyword/semantic/hybrid")
    layer: Optional[str] = Field(None, description="過濾層次: user/session/agent")
    top_k: int = Field(default=10, description="返回結果數量")
    storage_path: Optional[str] = Field(None, description="自訂資料路徑")


class EntityResponse(BaseModel):
    """實體響應"""
    name: str
    compiled_truth: str
    timeline: List[str]
    layer: str
    last_updated: str
    update_count: int
    metadata: Dict[str, Any]


class SearchResultResponse(BaseModel):
    """搜索結果響應"""
    name: str
    score: float
    layer: str
    matched_on: str


class SearchResponse(BaseModel):
    """搜索響應"""
    query: str
    method: str
    total: int
    results: List[SearchResultResponse]


class HealthResponse(BaseModel):
    """健康檢查響應"""
    status: str
    entities_count: int
    version: str


# ==================== Global State ====================

# 預設 storage path
DEFAULT_STORAGE = str(Path(__file__).parent / "entities.json")

# 全域 entity manager（懶載入）
_entity_manager: Optional[EntityManager] = None


def get_manager(storage_path: Optional[str] = None) -> EntityManager:
    """取得或建立 EntityManager"""
    global _entity_manager
    
    path = storage_path or DEFAULT_STORAGE
    
    if _entity_manager is None or str(_entity_manager.storage_path) != path:
        _entity_manager = EntityManager(path)
    
    return _entity_manager


# ==================== FastAPI App ====================

app = FastAPI(
    title="SumoMemory API",
    description="多層次記憶系統的 REST API",
    version="2.0.0"
)

# CORS 設定
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==================== Endpoints ====================

@app.get("/health", response_model=HealthResponse)
def health_check(storage_path: Optional[str] = None):
    """健康檢查"""
    manager = get_manager(storage_path)
    return HealthResponse(
        status="ok",
        entities_count=len(manager.list_entities()),
        version="2.0.0"
    )


@app.get("/entities", response_model=List[str])
def list_entities(
    layer: Optional[str] = None,
    storage_path: Optional[str] = None
):
    """列出所有實體"""
    manager = get_manager(storage_path)
    
    if layer:
        return manager.list_by_layer(layer)
    return manager.list_entities()


@app.get("/entity/{name}", response_model=EntityResponse)
def get_entity(
    name: str,
    storage_path: Optional[str] = None
):
    """取得實體詳情"""
    manager = get_manager(storage_path)
    
    entity = manager.get_entity(name)
    if not entity:
        raise HTTPException(status_code=404, detail=f"Entity '{name}' not found")
    
    return EntityResponse(
        name=entity.name,
        compiled_truth=entity.compiled_truth,
        timeline=entity.timeline,
        layer=entity.layer,
        last_updated=entity.last_updated,
        update_count=entity.update_count,
        metadata=entity.metadata
    )


@app.post("/entity", response_model=EntityResponse)
def create_or_update_entity(
    name: str,
    compiled_truth: str = "",
    storage_path: Optional[str] = None
):
    """建立或更新實體"""
    manager = get_manager(storage_path)
    
    entity = manager.get_or_create(name)
    if compiled_truth:
        entity.update_compiled_truth(compiled_truth)
    manager.save()
    
    return EntityResponse(
        name=entity.name,
        compiled_truth=entity.compiled_truth,
        timeline=entity.timeline,
        layer=entity.layer,
        last_updated=entity.last_updated,
        update_count=entity.update_count,
        metadata=entity.metadata
    )


@app.post("/record")
def record_event(request: RecordRequest):
    """記錄事件"""
    manager = get_manager(request.storage_path)
    manager.record_event(request.entity_name, request.event, request.layer)
    
    return {
        "status": "ok",
        "message": f"Event recorded for '{request.entity_name}'"
    }


@app.post("/update")
def update_truth(request: UpdateTruthRequest):
    """更新 compiled truth"""
    manager = get_manager(request.storage_path)
    manager.update_truth(request.entity_name, request.truth)
    
    return {
        "status": "ok",
        "message": f"Truth updated for '{request.entity_name}'"
    }


@app.post("/search", response_model=SearchResponse)
def search_entities(request: SearchRequest):
    """搜索實體"""
    manager = get_manager(request.storage_path)
    
    layer = request.layer if request.layer != 'all' else None
    results = manager.search(
        request.query,
        method=request.method,
        layer=layer,
        top_k=request.top_k
    )
    
    return SearchResponse(
        query=request.query,
        method=request.method,
        total=len(results),
        results=[
            SearchResultResponse(
                name=r.name,
                score=r.score,
                layer=r.layer,
                matched_on=r.matched_on
            )
            for r in results
        ]
    )


# ==================== Main ====================

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="SumoMemory REST API Server")
    parser.add_argument('--host', default='0.0.0.0', help='Server host')
    parser.add_argument('--port', type=int, default=8000, help='Server port')
    parser.add_argument('--storage', help='Entities storage path')
    parser.add_argument('--reload', action='store_true', help='Auto-reload on changes')
    
    args = parser.parse_args()
    
    # 設定全域 storage path
    global DEFAULT_STORAGE
    if args.storage:
        DEFAULT_STORAGE = args.storage
    
    print(f"🚀 啟動 SumoMemory API Server")
    print(f"   Host: {args.host}:{args.port}")
    print(f"   Storage: {DEFAULT_STORAGE}")
    print(f"   API Docs: http://{args.host}:{args.port}/docs")
    
    uvicorn.run(
        "api:app",
        host=args.host,
        port=args.port,
        reload=args.reload
    )


if __name__ == "__main__":
    main()
