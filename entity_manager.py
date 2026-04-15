"""
Entity Manager - 實體管理器（向後相容版本）
繼承 SumoMemory_V2 的 Entity 結構，增加 P0 欄位支援
"""

import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field, asdict


@dataclass
class Entity:
    """
    實體頁面 - 包含 Compiled Truth + Timeline 結構
    向後相容：支援舊版無 P0 欄位的資料
    """
    name: str
    compiled_truth: str = ""
    timeline: List[str] = field(default_factory=list)
    last_updated: str = ""
    update_count: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # P0 新增欄位（向後相容）
    sources: List[str] = field(default_factory=list)  # 記憶來源列表
    confidence: str = "medium"  # high|medium|low|unverified
    verification_status: str = "pending"  # verified|pending|disputed
    
    def __post_init__(self):
        if not self.last_updated:
            self.last_updated = datetime.now().strftime("%Y-%m-%d")
        # 向後相容驗證
        if self.confidence not in ["high", "medium", "low", "unverified"]:
            self.confidence = "medium"
        if self.verification_status not in ["verified", "pending", "disputed"]:
            self.verification_status = "pending"
    
    def add_to_timeline(self, event: str, source: str = "", source_type: str = "manual") -> None:
        """只增不刪的時間線新增"""
        timestamp = datetime.now().strftime("%Y-%m-%d")
        timeline_entry = f"{timestamp}: {event}"
        
        # 避免重複
        if timeline_entry not in self.timeline:
            self.timeline.append(timeline_entry)
            self.update_count += 1
            self.last_updated = datetime.now().strftime("%Y-%m-%d")
        
        # 記錄來源
        if source and source not in self.sources:
            self.sources.append(source)
    
    def update_compiled_truth(self, new_truth: str, source: str = "", confidence: str = "medium") -> None:
        """更新編纂後的最佳論述"""
        if not new_truth:
            return
        
        # 清除 markdown
        clean_truth = self._clean_markdown(new_truth)
        if not clean_truth:
            return
        
        # 檢查是否已存在
        if clean_truth in self.compiled_truth:
            return
        
        # 避免引入新的 markdown 標記
        if any(m in clean_truth for m in ['---', '#', '##', '*', '`', '|']):
            return
        
        # 追加而非覆蓋
        if self.compiled_truth:
            self.compiled_truth += "\n" + clean_truth
        else:
            self.compiled_truth = clean_truth
        
        self.last_updated = datetime.now().strftime("%Y-%m-%d")
        self.update_count += 1
        
        # 更新來源和 confidence
        if source and source not in self.sources:
            self.sources.append(source)
        
        # 取最高 confidence
        confidence_levels = {"high": 3, "medium": 2, "low": 1, "unverified": 0}
        if confidence_levels.get(confidence, 0) > confidence_levels.get(self.confidence, 2):
            self.confidence = confidence
        
        # 更新後設為 pending 驗證
        self.verification_status = "pending"
    
    def _clean_markdown(self, text: str) -> str:
        """清除 markdown 語法"""
        import re
        text = re.sub(r'^---.*?---', '', text, flags=re.DOTALL)
        text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
        text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
        text = re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)', r'\1', text)
        text = re.sub(r'`([^`]+)`', r'\1', text)
        text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
        text = re.sub(r'!\[([^\]]*)\]\([^)]+\)', '', text)
        text = re.sub(r'^[\-\*]\s+', '', text, flags=re.MULTILINE)
        text = re.sub(r'^---+$', '', text, flags=re.MULTILINE)
        return text.strip()
    
    def to_dict(self) -> Dict[str, Any]:
        """轉換為字典"""
        return asdict(self)
    
    def to_markdown(self) -> str:
        """轉換為 Markdown 格式"""
        timeline_md = "\n".join(f"- {event}" for event in self.timeline) if self.timeline else "無"
        
        status_emoji = {
            "verified": "✅",
            "pending": "⏳",
            "disputed": "⚠️"
        }
        
        return f"""# {self.name}

## Compiled Truth（當前最佳論述）
{self.compiled_truth or '尚無編纂內容'}

## Timeline（只增不刪的證據鏈）
{timeline_md}

## 📊 Verification Status
- **Confidence**: {self.confidence.upper()} {status_emoji.get(self.confidence, '')}
- **Status**: {self.verification_status} {status_emoji.get(self.verification_status, '')}

## Sources（來源列表）
{chr(10).join(f"- {src}" for src in self.sources) if self.sources else '無'}

## Metadata
- last_updated: {self.last_updated}
- update_count: {self.update_count}
"""
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Entity':
        """從字典建立實體（向後相容）"""
        # 向後相容：舊版沒有新欄位時給預設值
        if "sources" not in data:
            data["sources"] = []
        if "confidence" not in data:
            data["confidence"] = "medium"
        if "verification_status" not in data:
            data["verification_status"] = "pending"
        if "metadata" not in data:
            data["metadata"] = {}
        
        return cls(
            name=data.get('name', ''),
            compiled_truth=data.get('compiled_truth', ''),
            timeline=data.get('timeline', []),
            last_updated=data.get('last_updated', ''),
            update_count=data.get('update_count', 0),
            metadata=data.get('metadata', {}),
            sources=data.get('sources', []),
            confidence=data.get('confidence', 'medium'),
            verification_status=data.get('verification_status', 'pending')
        )
    
    def mark_verified(self) -> None:
        """標記為已驗證"""
        self.verification_status = "verified"
        self.last_updated = datetime.now().strftime("%Y-%m-%d")
    
    def mark_disputed(self) -> None:
        """標記為矛盾"""
        self.verification_status = "disputed"
        self.last_updated = datetime.now().strftime("%Y-%m-%d")


class EntityManager:
    """
    實體管理器 - 處理實體的 CRUD
    """
    
    def __init__(self, storage_path: str = None):
        """
        初始化實體管理器
        
        Args:
            storage_path: 實體資料存放路徑
        """
        if storage_path:
            self.storage_path = Path(storage_path)
        else:
            self.storage_path = Path(__file__).parent / "memories" / "entities.json"
        
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self.entities: Dict[str, Entity] = {}
        self.load()
    
    def load(self) -> None:
        """從 JSON 檔案載入實體"""
        if self.storage_path.exists():
            try:
                with open(self.storage_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                for name, entity_data in data.items():
                    self.entities[name] = Entity.from_dict(entity_data)
                
                print(f"[LOADED] {len(self.entities)} entities")
            except Exception as e:
                print(f"⚠️ 載入實體失敗: {e}")
    
    def save(self) -> None:
        """儲存實體到 JSON 檔案"""
        data = {name: entity.to_dict() for name, entity in self.entities.items()}
        
        with open(self.storage_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        print(f"[SAVED] {len(self.entities)} entities")
    
    def get_or_create(self, name: str) -> Entity:
        """取得或建立實體"""
        if name not in self.entities:
            self.entities[name] = Entity(name=name)
            print(f"[NEW] Entity: {name}")
        
        return self.entities[name]
    
    def record_event(self, entity_name: str, event: str, source: str = "", source_type: str = "manual") -> None:
        """為實體記錄事件"""
        entity = self.get_or_create(entity_name)
        entity.add_to_timeline(event, source, source_type)
        self.save()
    
    def update_truth(self, entity_name: str, new_truth: str, source: str = "", confidence: str = "medium") -> None:
        """更新實體的最佳論述"""
        entity = self.get_or_create(entity_name)
        entity.update_compiled_truth(new_truth, source, confidence)
        self.save()
    
    def get_entity(self, name: str) -> Optional[Entity]:
        """取得實體"""
        return self.entities.get(name)
    
    def list_entities(self) -> List[str]:
        """列出所有實體名稱"""
        return list(self.entities.keys())
    
    def to_markdown(self, name: str) -> str:
        """取得實體的 Markdown 格式"""
        entity = self.get_entity(name)
        if entity:
            return entity.to_markdown()
        return f"實體 '{name}' 不存在"
    
    def search(self, query: str) -> List[str]:
        """搜尋實體內容"""
        results = []
        query_lower = query.lower()
        
        for name, entity in self.entities.items():
            if (query_lower in name.lower() or 
                query_lower in entity.compiled_truth.lower() or
                any(query_lower in event.lower() for event in entity.timeline)):
                results.append(name)
        
        return results
    
    def get_verification_summary(self) -> Dict[str, int]:
        """取得驗證狀態統計"""
        summary = {"verified": 0, "pending": 0, "disputed": 0}
        for entity in self.entities.values():
            summary[entity.verification_status] = summary.get(entity.verification_status, 0) + 1
        return summary


def get_entity_manager(storage_path: str = None) -> EntityManager:
    """取得實體管理器"""
    return EntityManager(storage_path=storage_path)


# ==================== 測試 ====================

if __name__ == "__main__":
    print("=== EntityManager (MindForge) 測試 ===\n")
    
    # 建立測試管理器
    manager = get_entity_manager("C:/butler_sumo/developing_tools/SumoMemory_MindForge/memories/entities.json")
    
    # 測試 1: 建立實體並記錄事件（包含 source）
    print("1. 測試記錄事件（含 source）:")
    manager.record_event("老爺", "討論 SumoMemory 改善方向", 
                         source="https://telegram.me/message/12345", source_type="chat")
    manager.record_event("老爺", "確認 GitHub 上傳 SOP", 
                         source="https://telegram.me/message/12346", source_type="chat")
    
    # 測試 2: 更新 compiled truth（含 confidence）
    print("\n2. 測試更新真理:")
    manager.update_truth("老爺", "老爺是張家的家主", 
                        source="https://telegram.me/message/12345", confidence="high")
    manager.update_truth("老爺", "主要使用 Telegram 與蘇茉溝通",
                        source="https://telegram.me/message/12346", confidence="high")
    
    # 測試 3: 驗證狀態
    print("\n3. 驗證狀態統計:")
    print(f"   {manager.get_verification_summary()}")
    
    # 測試 4: 向後相容
    print("\n4. 向後相容測試:")
    old_style = {
        "name": "舊客戶",
        "compiled_truth": "舊格式",
        "timeline": ["2026-04-13: 舊事件"],
        "last_updated": "2026-04-13",
        "update_count": 1,
        "metadata": {}
    }
    old_entity = Entity.from_dict(old_style)
    print(f"   sources: {old_entity.sources} (default: [])")
    print(f"   confidence: {old_entity.confidence} (default: medium)")
    print(f"   verification_status: {old_entity.verification_status} (default: pending)")
    
    # 測試 5: 輸出 Markdown
    print("\n5. 老爺的 Entity Page:")
    print(manager.to_markdown("老爺"))
    
    print("\n✅ 測試完成")