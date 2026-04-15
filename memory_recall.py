"""
SumoMemory V3 - 回溯模組
回傳時包含 atoms，信心分數 < 0.6 時主動標注需要補充
"""

import json
import os
from datetime import datetime
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field, asdict


# === 載入相同的資料結構 ===

# === Privacy Tags ===
PRIVACY_TAGS = ["🔒private", "📍internal", "🔓public"]


# === Privacy 過濾器 ===

def filter_by_privacy(results: List[Dict[str, Any]], show_privacy: str = "🔓public") -> List[Dict[str, Any]]:
    """
    根據隱私等級過濾結果
    
    Args:
        results: 記憶結果列表
        show_privacy: 要顯示的隱私等級
            - "🔓public" - 只顯示 public
            - "📍internal" - 顯示 internal + public  
            - "🔒private" - 顯示所有
        
    Returns:
        過濾後的結果
    """
    # Privacy 等級權重（數字越大越敏感）
    privacy_weights = {"🔓public": 0, "📍internal": 1, "🔒private": 2}
    show_weight = privacy_weights.get(show_privacy, 0)
    
    filtered = []
    for r in results:
        mem_privacy = r.get("privacy", "🔓public")
        mem_weight = privacy_weights.get(mem_privacy, 0)
        
        # 只顯示權重 <= show_weight 的記憶
        if mem_weight <= show_weight:
            filtered.append(r)
    
    return filtered


def get_privacy_summary(results: List[Dict[str, Any]]) -> Dict[str, int]:
    """取得隱私分佈統計"""
    summary = {"🔓public": 0, "📍internal": 0, "🔒private": 0}
    for r in results:
        privacy = r.get("privacy", "🔓public")
        if privacy in summary:
            summary[privacy] += 1
    return summary


@dataclass
class MemoryRecord:
    """記憶記錄 - 支援 atoms 的完整結構"""
    id: str = ""
    content: str = ""
    atoms: List[Dict[str, Any]] = field(default_factory=list)
    entities: List[str] = field(default_factory=list)
    keywords: List[str] = field(default_factory=list)
    unknown_gaps: List[str] = field(default_factory=list)
    confidence: float = 0.85
    source: str = ""
    timestamp: str = ""
    last_verified: str = ""
    privacy: str = "🔓public"  # 📇 Privacy Tag
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MemoryRecord':
        # 向後相容：舊資料沒有 privacy 欄位時給預設值
        if "privacy" not in data:
            data["privacy"] = "🔓public"
        return cls(**data)


# === 回溯管理器 ===

class MemoryRecall:
    """記憶回溯管理器"""
    
    def __init__(self, storage_path: str = None):
        if storage_path:
            self.storage_path = storage_path
        else:
            base = os.path.dirname(os.path.abspath(__file__))
            self.storage_path = os.path.join(base, "memories.json")
        
        self.memories: Dict[str, MemoryRecord] = {}
        self.load()
    
    def load(self) -> None:
        """從 JSON 載入"""
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                for mem_id, mem_data in data.items():
                    self.memories[mem_id] = MemoryRecord.from_dict(mem_data)
                
                print(f"[LOADED] {len(self.memories)} memories")
            except Exception as e:
                print(f"⚠️ 載入失敗: {e}")
    
    def recall(self, query: str, min_confidence: float = 0.0, privacy: str = "🔓public", progressive: bool = False) -> Dict[str, Any]:
        """
        回溯記憶
        
        Args:
            query: 查詢關鍵字
            min_confidence: 最低信心分數門檻
            privacy: 隱私等級過濾 (🔓public/📍internal/🔒private)
            progressive: 是否啟用 3 層 Progressive Disclosure
            
        Returns:
            包含 atoms 的結果字典
        """
        query_lower = query.lower()
        results = []
        
        for mem_id, mem in self.memories.items():
            # 檢查信心分數
            if min_confidence > 0 and mem.confidence < min_confidence:
                continue
            
            # 搜尋內容
            if (query_lower in mem.content.lower() or
                query_lower in mem.source.lower() or
                any(query_lower in atom.get("text", "").lower() for atom in mem.atoms)):
                results.append(mem)
        
        # 隱私過濾
        results = self._filter_by_privacy(results, privacy)
        
        # 建構回傳格式
        output = {
            "query": query,
            "count": len(results),
            "privacy_filter": privacy,
            "results": []
        }
        
        # 📊 Token 成本追蹤
        read_tokens = 0
        write_tokens = 0  # recall 不寫入，故為 0
        
        for mem in results:
            # 📊 Token 估算：content length / 4
            content_len = len(mem.content)
            if mem.atoms:
                for atom in mem.atoms:
                    content_len += len(atom.get("text", ""))
            mem_tokens = content_len // 4
            read_tokens += mem_tokens
            
            # 🎯 Progressive Disclosure 處理
            if progressive:
                result_item = {
                    "id": mem.id,
                    "summary": mem.content[:20] + ("..." if len(mem.content) > 20 else ""),  # 20字概要
                    "details": mem.content[:200] + ("..." if len(mem.content) > 200 else ""),  # 200字內容
                    "atoms": mem.atoms,  # 完整原子事實
                    "confidence": mem.confidence,
                    "source": mem.source,
                    "timestamp": mem.timestamp,
                    "last_verified": mem.last_verified,
                    "unknown_gaps": mem.unknown_gaps,
                    "privacy": mem.privacy,
                    "needs_verification": mem.confidence < 0.6
                }
            else:
                result_item = {
                    "id": mem.id,
                    "content": mem.content,
                    "atoms": mem.atoms,
                    "confidence": mem.confidence,
                    "source": mem.source,
                    "timestamp": mem.timestamp,
                    "last_verified": mem.last_verified,
                    "unknown_gaps": mem.unknown_gaps,
                    "privacy": mem.privacy,
                    "needs_verification": mem.confidence < 0.6
                }
            output["results"].append(result_item)
        
        # 📊 Token 成本追蹤
        output["token_summary"] = {
            "read_tokens": read_tokens,
            "write_tokens": write_tokens,
            "total_tokens": read_tokens + write_tokens
        }
        
        # 🎯 全域標注：如果沒有結果或信心分數低
        if not results:
            output["warning"] = "找不到相關記憶"
        elif any(r["confidence"] < 0.6 for r in output["results"]):
            output["low_confidence_warning"] = "部分記憶信心分數 < 0.6，建議补充来源資訊"
        
        return output
    
    def _filter_by_privacy(self, memories: List[MemoryRecord], show_privacy: str = "🔓public") -> List[MemoryRecord]:
        """根據隱私等級過濾記憶"""
        # Privacy 等級權重
        privacy_weights = {"🔓public": 0, "📍internal": 1, "🔒private": 2}
        show_weight = privacy_weights.get(show_privacy, 0)
        
        filtered = []
        for mem in memories:
            mem_privacy = getattr(mem, "privacy", "🔓public")
            mem_weight = privacy_weights.get(mem_privacy, 0)
            if mem_weight <= show_weight:
                filtered.append(mem)
        
        return filtered
    
    def recall_detailed(self, memory_id: str, privacy: str = "🔓public") -> Optional[Dict[str, Any]]:
        """
        取得單一記憶的詳細資訊
        
        Args:
            memory_id: 記憶 ID
            privacy: 隱私等級過濾
            
        Returns:
            包含 atoms 的詳細結果
        """
        mem = self.memories.get(memory_id)
        if not mem:
            return None
        
        # 隱私檢查
        privacy_weights = {"🔓public": 0, "📍internal": 1, "🔒private": 2}
        show_weight = privacy_weights.get(privacy, 0)
        mem_privacy = getattr(mem, "privacy", "🔓public")
        mem_weight = privacy_weights.get(mem_privacy, 2)
        
        if mem_weight > show_weight:
            return None
        
        # 📊 Token 估算
        content_len = len(mem.content)
        if mem.atoms:
            for atom in mem.atoms:
                content_len += len(atom.get("text", ""))
        estimated_tokens = content_len // 4
        
        return {
            "id": mem.id,
            "content": mem.content,
            "atoms": mem.atoms,
            "entities": mem.entities,
            "keywords": mem.keywords,
            "confidence": mem.confidence,
            "source": mem.source,
            "timestamp": mem.timestamp,
            "last_verified": mem.last_verified,
            "unknown_gaps": mem.unknown_gaps,
            "privacy": mem.privacy,  # 📇 Privacy Tag
            "estimated_tokens": f"~{estimated_tokens}",
            "needs_verification": mem.confidence < 0.6
        }
    
    def search_by_confidence(self, threshold: float = 0.6) -> List[Dict[str, Any]]:
        """
        依信心分數搜尋
        
        Args:
            threshold: 信心分數門檻
            
        Returns:
            低信心分數的記憶列表（需要補充）
        """
        low_confidence = []
        
        for mem_id, mem in self.memories.items():
            if mem.confidence < threshold:
                low_confidence.append({
                    "id": mem.id,
                    "content": mem.content[:100] + "...",
                    "confidence": mem.confidence,
                    "source": mem.source,
                    "unknown_gaps": mem.unknown_gaps
                })
        
        return low_confidence
    
    def list_all(self, privacy: str = "🔓public") -> List[Dict[str, Any]]:
        """列出所有記憶"""
        memories = self._filter_by_privacy(list(self.memories.values()), privacy)
        return [
            {
                "id": mem.id,
                "content": mem.content[:60] + "...",
                "confidence": mem.confidence,
                "timestamp": mem.timestamp,
                "privacy": getattr(mem, "privacy", "🔓public")
            }
            for mem in memories
        ]


# === API 匯入 ===

def get_privacy_level_for_context(context: Dict[str, Any] = None) -> str:
    """
    根據呼叫者 context 決定隱私等級
    
    Args:
        context: 呼叫者上下文，包含 channel, chat_type, user_id 等
        
    Returns:
        隱私等級: 🔓public / 📍internal / 🔒private
    """
    if not context:
        return "🔓public"
    
    # 老爺私聊 → private
    if context.get("chat_type") == "private" and context.get("is_owner", False):
        return "🔒private"
    
    # 蘇茉家族群組 → internal
    if context.get("chat_type") in ["group", "supergroup"]:
        return "📍internal"
    
    # 預設 public
    return "🔓public"


# === CLI ===

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="SumoMemory Recall")
    parser.add_argument('--query', help='Query keyword')
    parser.add_argument('--id', help='Memory ID for detailed recall')
    parser.add_argument('--min-confidence', type=float, default=0.0, help='Minimum confidence')
    parser.add_argument('--low-confidence', action='store_true', help='Show low confidence memories')
    parser.add_argument('--privacy', choices=['🔓public', '📍internal', '🔒private'], default='🔓public', help='Privacy level filter')
    parser.add_argument('--path', help='Storage path')
    parser.add_argument('--format', choices=['json', 'markdown'], default='json', help='Output format')
    parser.add_argument('--progressive', action='store_true', help='Enable 3-layer Progressive Disclosure')
    
    args = parser.parse_args()
    
    recall = MemoryRecall(args.path)
    
    if args.id:
        # 詳細回憶
        result = recall.recall_detailed(args.id, args.privacy)
        if result:
            import json
            if args.format == 'json':
                print(json.dumps(result, ensure_ascii=False, indent=2))
            else:
                # Markdown 格式
                print(f"# {result['id']}")
                print(f"\n## Content\n{result['content']}")
                print(f"\n## Atoms")
                for i, atom in enumerate(result['atoms'], 1):
                    print(f"{i}. **{atom.get('text', '')}**")
                    print(f"   - source: {atom.get('source', 'N/A')}")
                    print(f"   - confidence: {atom.get('confidence', 'N/A')}")
                print(f"\n## Confidence: {result['confidence']}")
                if result['needs_verification']:
                    print("⚠️ **需要補充來源資訊**")
        else:
            print(f"Memory not found: {args.id}")
    
    elif args.query:
        # 搜尋
        result = recall.recall(args.query, args.min_confidence, args.privacy, args.progressive)
        import json
        print(json.dumps(result, ensure_ascii=False, indent=2))
        
        if result.get('low_confidence_warning'):
            print(f"\n{result['low_confidence_warning']}")
    
    elif args.low_confidence:
        # 低信心分數列表
        results = recall.search_by_confidence()
        import json
        print(json.dumps(results, ensure_ascii=False, indent=2))
    
    else:
        # 列出所有
        results = recall.list_all(args.privacy)
        import json
        print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()