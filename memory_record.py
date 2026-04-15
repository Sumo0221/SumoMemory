"""
Memory Record - 記憶記錄結構
P0: source, source_type, confidence, verification_status 必填
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import List, Optional, Dict, Any
import uuid
import json


@dataclass
class MemoryRecord:
    """
    記憶記錄 - 包含 P0 必填欄位
    """
    # P0 必填欄位
    id: str = field(default_factory=lambda: f"mem_{datetime.now().strftime('%Y%m%d')}_{uuid.uuid4().hex[:6]}")
    content: str = ""
    
    # source - 記憶來源（必填）
    source: str = ""
    source_type: str = "manual"  # url|chat|manual|api|file
    
    # confidence - 可信度（必填）
    confidence: str = "medium"  # high|medium|low|unverified
    
    # verification_status - 驗證狀態（必填）
    verification_status: str = "pending"  # verified|pending|disputed
    
    # 時間戳記
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    # 可選欄位
    entity_ref: Optional[str] = None  # 關聯實體
    tags: List[str] = field(default_factory=list)
    embedding: Optional[List[float]] = None  # 向量嵌入
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        """初始化後處理"""
        # 驗證 source_type
        valid_types = ["url", "chat", "manual", "api", "file"]
        if self.source_type not in valid_types:
            self.source_type = "manual"
        
        # 驗證 confidence
        valid_confidence = ["high", "medium", "low", "unverified"]
        if self.confidence not in valid_confidence:
            self.confidence = "medium"
        
        # 驗證 verification_status
        valid_status = ["verified", "pending", "disputed"]
        if self.verification_status not in valid_status:
            self.verification_status = "pending"
    
    def to_dict(self) -> Dict[str, Any]:
        """轉換為字典"""
        return asdict(self)
    
    def to_json(self) -> str:
        """轉換為 JSON 字串"""
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MemoryRecord':
        """從字典建立記憶記錄"""
        # 向後相容：舊格式沒有新欄位時給預設值
        if "source" not in data:
            data["source"] = ""
        if "source_type" not in data:
            data["source_type"] = "manual"
        if "confidence" not in data:
            data["confidence"] = "medium"
        if "verification_status" not in data:
            data["verification_status"] = "pending"
        if "entity_ref" not in data:
            data["entity_ref"] = None
        if "tags" not in data:
            data["tags"] = []
        if "embedding" not in data:
            data["embedding"] = None
        if "metadata" not in data:
            data["metadata"] = {}
        
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
    
    def update_content(self, new_content: str) -> None:
        """更新內容（會觸發 updated_at 更新）"""
        self.content = new_content
        self.updated_at = datetime.now().isoformat()
        # 更新後設為 pending，需要重新驗證
        self.verification_status = "pending"
    
    def mark_verified(self) -> None:
        """標記為已驗證"""
        self.verification_status = "verified"
        self.updated_at = datetime.now().isoformat()
    
    def mark_disputed(self) -> None:
        """標記為矛盾"""
        self.verification_status = "disputed"
        self.updated_at = datetime.now().isoformat()
    
    def get_summary(self) -> str:
        """取得摘要"""
        return f"[{self.confidence.upper()}] {self.content[:50]}... (src: {self.source_type}, status: {self.verification_status})"


class MemoryStore:
    """
    記憶儲存 - 管理多個 MemoryRecord
    """
    
    def __init__(self, storage_path: str = None):
        """
        初始化記憶儲存
        
        Args:
            storage_path: 儲存檔案路徑
        """
        self.storage_path = storage_path
        self.records: Dict[str, MemoryRecord] = {}
        
        if storage_path:
            self.load()
    
    def load(self) -> None:
        """從 JSON 載入記憶"""
        if self.storage_path:
            import os
            if os.path.exists(self.storage_path):
                try:
                    with open(self.storage_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    
                    for key, record_data in data.items():
                        self.records[key] = MemoryRecord.from_dict(record_data)
                    
                    print(f"[LOADED] {len(self.records)} memory records")
                except Exception as e:
                    print(f"⚠️ 載入失敗: {e}")
    
    def save(self) -> None:
        """儲存到 JSON"""
        if self.storage_path:
            data = {k: v.to_dict() for k, v in self.records.items()}
            
            with open(self.storage_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            print(f"[SAVED] {len(self.records)} memory records")
    
    def add(self, record: MemoryRecord) -> None:
        """新增記憶"""
        self.records[record.id] = record
        self.save()
    
    def get(self, record_id: str) -> Optional[MemoryRecord]:
        """取得記憶"""
        return self.records.get(record_id)
    
    def list_all(self) -> List[MemoryRecord]:
        """列出所有記憶"""
        return list(self.records.values())
    
    def find_by_entity(self, entity_name: str) -> List[MemoryRecord]:
        """找出關聯特定實體的記憶"""
        return [r for r in self.records.values() if r.entity_ref == entity_name]
    
    def find_by_confidence(self, confidence: str) -> List[MemoryRecord]:
        """找出特定可信度的記憶"""
        return [r for r in self.records.values() if r.confidence == confidence]
    
    def find_pending(self) -> List[MemoryRecord]:
        """找出待驗證的記憶"""
        return [r for r in self.records.values() if r.verification_status == "pending"]
    
    def find_disputed(self) -> List[MemoryRecord]:
        """找出矛盾的記憶"""
        return [r for r in self.records.values() if r.verification_status == "disputed"]


# ==================== 測試 ====================

if __name__ == "__main__":
    print("=== MemoryRecord 測試 ===\n")
    
    # 測試 1: 建立新記憶（必填欄位）
    print("1. 建立新記憶:")
    record = MemoryRecord(
        content="老爺討論 SumoMemory 改善方向",
        source="https://telegram.me/message/12345",
        source_type="chat",
        confidence="high",
        verification_status="verified",
        entity_ref="老爺",
        tags=["sumo-memory", "討論"]
    )
    print(f"   ID: {record.id}")
    print(f"   Summary: {record.get_summary()}")
    
    # 測試 2: 向後相容測試
    print("\n2. 向後相容測試:")
    old_style = {
        "id": "mem_old_001",
        "content": "舊格式記憶",
        "created_at": "2026-04-13T10:00:00",
        "updated_at": "2026-04-13T10:00:00"
    }
    migrated = MemoryRecord.from_dict(old_style)
    print(f"   source_type: {migrated.source_type} (default: manual)")
    print(f"   confidence: {migrated.confidence} (default: medium)")
    print(f"   verification_status: {migrated.verification_status} (default: pending)")
    
    # 測試 3: 記憶儲存
    print("\n3. 記憶儲存:")
    store = MemoryStore("C:/butler_sumo/developing_tools/SumoMemory_MindForge/raw/memories.json")
    store.add(record)
    print(f"   Total records: {len(store.records)}")
    
    print("\n✅ 測試完成")