"""
SumoMemory V3.1 - 回溯模組 (RDT 增強版)
- 動態調整推理深度：根據查詢複雜度自動調整
- 多方向探索記憶關聯：從多個維度關聯記憶
"""

import json
import os
from datetime import datetime
from typing import List, Dict, Any, Optional, Set
from dataclasses import dataclass, field, asdict
import re


# === Privacy Tags ===
PRIVACY_TAGS = ["🔒private", "📍internal", "🔓public"]


# === 查詢複雜度分析器 ===

class QueryComplexityAnalyzer:
    """分析查詢複雜度，決定推理深度"""
    
    # 簡單關鍵字（不需要深度推理）
    SIMPLE_KEYWORDS = [
        "是什麼", "是誰", "哪裡", "多少", "什麼時候",
        "what", "who", "where", "how many", "when",
        "定義", "說明", "介绍"
    ]
    
    # 複雜關鍵字（需要深度推理）
    COMPLEX_KEYWORDS = [
        "為什麼", "如何", "怎麼做", "為何", "原因",
        "why", "how to", "原因", "分析", "比較", "差異",
        "哪個好", "選擇", "建議", "推薦", "方案"
    ]
    
    # 實體關鍵字（需要多跳關聯）
    ENTITY_KEYWORDS = [
        "相關", "有關", "和", "與", "or", "and", "或",
        "類似", "相同", "相反", "比較"
    ]
    
    @classmethod
    def analyze(cls, query: str) -> Dict[str, Any]:
        """
        分析查詢複雜度
        
        Returns:
            dict: {
                "complexity": "simple" | "moderate" | "complex",
                "depth": 2-16,  # RDT 推理深度
                "needs_multi_hop": bool,  # 是否需要多跳關聯
                "reasoning_type": "direct" | "associative" | "causal"
            }
        """
        query_lower = query.lower()
        
        # 計算分數
        score = 0
        
        # 複雜關鍵字
        for kw in cls.COMPLEX_KEYWORDS:
            if kw in query_lower:
                score += 3
        
        # 實體關鍵字
        for kw in cls.ENTITY_KEYWORDS:
            if kw in query_lower:
                score += 2
        
        # 問句數量
        question_count = query.count('?') + query.count('？')
        score += question_count * 2
        
        # 查詢長度（過長可能複雜）
        if len(query) > 50:
            score += 2
        if len(query) > 100:
            score += 3
        
        # 確定複雜度與深度
        if score >= 6:
            complexity = "complex"
            depth = 16
            reasoning_type = "causal"
        elif score >= 3:
            complexity = "moderate"
            depth = 8
            reasoning_type = "associative"
        else:
            complexity = "simple"
            depth = 2
            reasoning_type = "direct"
        
        needs_multi_hop = any(kw in query_lower for kw in cls.ENTITY_KEYWORDS) or score >= 4
        
        return {
            "complexity": complexity,
            "depth": depth,
            "needs_multi_hop": needs_multi_hop,
            "reasoning_type": reasoning_type,
            "score": score
        }


# === 記憶關聯探索器 ===

class MemoryAssociator:
    """多方向探索記憶關聯"""
    
    def __init__(self, memories: Dict[str, 'MemoryRecord']):
        self.memories = memories
    
    def expand_entities(self, entities: List[str]) -> Set[str]:
        """展開實體關聯"""
        expanded = set(entities)
        
        for mem_id, mem in self.memories.items():
            for entity in entities:
                # 名稱相似
                if entity.lower() in mem.id.lower() or entity.lower() in " ".join(mem.entities).lower():
                    expanded.update(mem.entities)
                # 關鍵字重疊
                for kw in mem.keywords:
                    if kw.lower() in entity.lower() or entity.lower() in kw.lower():
                        expanded.update(mem.keywords)
        
        return expanded
    
    def find_related_by_atoms(self, atoms: List[Dict], query: str) -> List[tuple]:
        """透過 atoms 找關聯"""
        related = []
        query_lower = query.lower()
        
        for mem_id, mem in self.memories.items():
            # 檢查 atoms 是否相關
            for atom in mem.atoms:
                atom_text = atom.get("text", "").lower()
                # 關鍵字重疊
                if any(kw in atom_text for kw in query_lower.split() if len(kw) > 2):
                    related.append((mem_id, mem, 0.8))
                # 共同實體
                for entity in atoms:
                    if entity in atom_text:
                        related.append((mem_id, mem, 0.6))
        
        return related
    
    def find_temporal_related(self, timestamp: str) -> List[tuple]:
        """找時間相關的記憶"""
        related = []
        
        if not timestamp:
            return related
        
        base_date = timestamp[:7]  # YYYY-MM
        
        for mem_id, mem in self.memories.items():
            if mem.timestamp[:7] == base_date:
                related.append((mem_id, mem, 0.5))
            elif abs(len(mem.timestamp or "") - len(timestamp)) > 0:
                # 鄰近月份
                try:
                    if mem.timestamp[:4] == timestamp[:4]:
                        related.append((mem_id, mem, 0.3))
                except:
                    pass
        
        return related
    
    def find_causal_chain(self, query: str, depth: int) -> List[List[str]]:
        """找因果鏈（多跳推理）"""
        chains = []
        query_lower = query.lower()
        
        # 建立關鍵字索引
        keyword_to_mems = {}
        for mem_id, mem in self.memories.items():
            for kw in mem.keywords:
                kw_lower = kw.lower()
                if kw_lower not in keyword_to_mems:
                    keyword_to_mems[kw_lower] = []
                keyword_to_mems[kw_lower].append(mem_id)
        
        # BFS 搜索因果鏈
        visited = set()
        queue = [(query_lower.split()[:2], [])]  # (關鍵字路徑, 到達的記憶)
        
        for keywords, path in queue:
            if len(path) >= depth:
                continue
            
            for i, kw in enumerate(keywords):
                if kw in visited:
                    continue
                visited.add(kw)
                
                for mem_id in keyword_to_mems.get(kw, []):
                    if mem_id not in path:
                        new_path = path + [mem_id]
                        chains.append(new_path)
                        
                        # 繼續探索
                        next_keywords = self.memories[mem_id].keywords[:2]
                        queue.append((next_keywords, new_path))
        
        return chains[:10]  # 最多 10 條因果鏈


# === Privacy 過濾器 ===

def filter_by_privacy(results: List[Dict[str, Any]], show_privacy: str = "🔓public") -> List[Dict[str, Any]]:
    """根據隱私等級過濾結果"""
    privacy_weights = {"🔓public": 0, "📍internal": 1, "🔒private": 2}
    show_weight = privacy_weights.get(show_privacy, 0)
    
    filtered = []
    for r in results:
        mem_privacy = r.get("privacy", "🔓public")
        mem_weight = privacy_weights.get(mem_privacy, 0)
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
    privacy: str = "🔓public"
    
    # RDT 新增：關聯記憶
    related_ids: List[str] = field(default_factory=list)
    reasoning_chain: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MemoryRecord':
        if "privacy" not in data:
            data["privacy"] = "🔓public"
        return cls(**data)


# === 回溯管理器 (RDT 增強版) ===

class MemoryRecall:
    """記憶回溯管理器 - RDT 增強版"""
    
    def __init__(self, storage_path: str = None):
        if storage_path:
            self.storage_path = storage_path
        else:
            base = os.path.dirname(os.path.abspath(__file__))
            self.storage_path = os.path.join(base, "memories.json")
        
        self.memories: Dict[str, MemoryRecord] = {}
        self.associator = None  # 延遲初始化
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
        
        # 初始化關聯探索器
        self.associator = MemoryAssociator(self.memories)
    
    def recall(self, query: str, min_confidence: float = 0.0, privacy: str = "🔓public", 
             progressive: bool = False, rdt_depth: int = None) -> Dict[str, Any]:
        """
        回溯記憶 (RDT 增強版)
        
        Args:
            query: 查詢關鍵字
            min_confidence: 最低信心分數門檻
            privacy: 隱私等級過濾
            progressive: 是否啟用 Progressive Disclosure
            rdt_depth: 指定 RDT 推理深度（可選，預設自動分析）
            
        Returns:
            包含 RDT 推理資訊的結果字典
        """
        # 📊 分析查詢複雜度
        complexity = QueryComplexityAnalyzer.analyze(query)
        
        # 使用指定深度或自動分析深度
        depth = rdt_depth if rdt_depth else complexity["depth"]
        
        # 🔍 第一層：直接搜索
        direct_results = self._direct_search(query, min_confidence)
        
        # 🔍 多層推理探索
        expanded_results = []
        
        if depth > 2 and complexity["needs_multi_hop"]:
            # 執行多跳搜索
            expanded_results = self._multi_hop_search(query, depth, complexity)
        
        if depth > 4 and complexity["reasoning_type"] == "causal":
            # 執行因果鏈推理
            causal_chains = self.associator.find_causal_chain(query, depth // 4)
            for chain in causal_chains:
                for mem_id in chain:
                    if mem_id in self.memories:
                        mem = self.memories[mem_id]
                        if mem.confidence >= min_confidence:
                            expanded_results.append(mem)
        
        # 合併結果（去重）
        all_results = self._merge_results(direct_results, expanded_results)
        
        # 隱私過濾
        all_results = self._filter_by_privacy(all_results, privacy)
        
        # 📊 Token 成本追蹤
        read_tokens = sum(len(m.content) // 4 for m in all_results)
        
        # 建構回傳格式
        output = {
            "query": query,
            "count": len(all_results),
            "privacy_filter": privacy,
            "rdt": {
                "depth_used": depth,
                "complexity": complexity["complexity"],
                "reasoning_type": complexity["reasoning_type"],
                "needs_multi_hop": complexity["needs_multi_hop"],
                "multi_hop_results": len(expanded_results)
            },
            "results": []
        }
        
        for mem in all_results:
            if progressive:
                result_item = {
                    "id": mem.id,
                    "summary": mem.content[:20] + ("..." if len(mem.content) > 20 else ""),
                    "details": mem.content[:200] + ("..." if len(mem.content) > 200 else ""),
                    "atoms": mem.atoms,
                    "confidence": mem.confidence,
                    "entities": mem.entities,
                    "keywords": mem.keywords,
                    "related_ids": mem.related_ids,
                    "reasoning_chain": mem.reasoning_chain,
                    "source": mem.source,
                    "timestamp": mem.timestamp,
                    "privacy": mem.privacy,
                    "needs_verification": mem.confidence < 0.6
                }
            else:
                result_item = {
                    "id": mem.id,
                    "content": mem.content,
                    "atoms": mem.atoms,
                    "confidence": mem.confidence,
                    "entities": mem.entities,
                    "keywords": mem.keywords,
                    "related_ids": mem.related_ids,
                    "source": mem.source,
                    "timestamp": mem.timestamp,
                    "privacy": mem.privacy,
                    "needs_verification": mem.confidence < 0.6
                }
            output["results"].append(result_item)
        
        # 📊 Token 成本追蹤
        output["token_summary"] = {
            "read_tokens": read_tokens,
            "write_tokens": 0,
            "total_tokens": read_tokens
        }
        
        # 🎯 警告處理
        if not all_results:
            output["warning"] = "找不到相關記憶"
        elif any(r.confidence < 0.6 for r in all_results):
            output["low_confidence_warning"] = "部分記憶信心分數 < 0.6，建議補充來源資訊"
        
        return output
    
    def _direct_search(self, query: str, min_confidence: float) -> List[MemoryRecord]:
        """直接關鍵字搜索"""
        query_lower = query.lower()
        results = []
        
        for mem_id, mem in self.memories.items():
            if min_confidence > 0 and mem.confidence < min_confidence:
                continue
            
            # 內容匹配
            if query_lower in mem.content.lower():
                results.append(mem)
                continue
            
            # 實體匹配
            if any(query_lower in e.lower() for e in mem.entities):
                results.append(mem)
                continue
            
            # 關鍵字匹配
            if any(query_lower in kw.lower() for kw in mem.keywords):
                results.append(mem)
                continue
            
            # atoms 匹配
            if any(query_lower in atom.get("text", "").lower() for atom in mem.atoms):
                results.append(mem)
        
        return results
    
    def _multi_hop_search(self, query: str, depth: int, complexity: Dict) -> List[MemoryRecord]:
        """多跳關聯搜索"""
        results = []
        query_lower = query.lower()
        
        # 提取查詢中的實體
        entities = []
        for mem_id, mem in self.memories.items():
            for entity in mem.entities:
                if entity.lower() in query_lower:
                    entities.append(entity)
        
        # 第一跳：直接相關
        if entities:
            expanded = self.associator.expand_entities(entities)
            for mem_id, mem in self.memories.items():
                if any(e in expanded for e in mem.entities):
                    results.append(mem)
        
        # 第二跳+：透過 atoms 找關聯
        if depth > 4:
            for mem_id, mem in self.memories.items():
                # 找相關 atoms 的記憶
                for kw in query_lower.split():
                    if len(kw) > 2:
                        for atom in mem.atoms:
                            if kw in atom.get("text", "").lower():
                                results.append(mem)
                                break
        
        return results
    
    def _merge_results(self, direct: List[MemoryRecord], expanded: List[MemoryRecord]) -> List[MemoryRecord]:
        """合併並去重結果"""
        seen = set()
        results = []
        
        for mem in direct + expanded:
            if mem.id not in seen:
                seen.add(mem.id)
                results.append(mem)
        
        # 按信心分數排序
        results.sort(key=lambda m: m.confidence, reverse=True)
        
        return results[:20]  # 最多 20 條
    
    def _filter_by_privacy(self, memories: List[MemoryRecord], show_privacy: str = "🔓public") -> List[MemoryRecord]:
        """根據隱私等級過濾"""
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
        """取得單一記憶的詳細資訊"""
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
            "privacy": mem.privacy,
            "related_ids": mem.related_ids,
            "reasoning_chain": mem.reasoning_chain,
            "estimated_tokens": f"~{estimated_tokens}",
            "needs_verification": mem.confidence < 0.6
        }
    
    def analyze_query(self, query: str) -> Dict[str, Any]:
        """分析查詢複雜度（供外部呼叫）"""
        return QueryComplexityAnalyzer.analyze(query)
    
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
    """根據呼叫者 context 決定隱私等級"""
    if not context:
        return "🔓public"
    
    if context.get("chat_type") == "private" and context.get("is_owner", False):
        return "🔒private"
    
    if context.get("chat_type") in ["group", "supergroup"]:
        return "📍internal"
    
    return "🔓public"


# === CLI ===

def main():
    import argparse
    import sys
    
    # 設定 UTF-8 encoding
    if sys.stdout.encoding != 'utf-8':
        sys.stdout.reconfigure(encoding='utf-8')
    
    parser = argparse.ArgumentParser(description="SumoMemory Recall (RDT Enhanced)")
    parser.add_argument('--query', help='Query keyword')
    parser.add_argument('--id', help='Memory ID for detailed recall')
    parser.add_argument('--min-confidence', type=float, default=0.0, help='Minimum confidence')
    parser.add_argument('--analyze', help='Analyze query complexity')
    parser.add_argument('--privacy', choices=['🔓public', '📍internal', '🔒private'], default='🔓public', help='Privacy level filter')
    parser.add_argument('--path', help='Storage path')
    parser.add_argument('--format', choices=['json', 'markdown'], default='json', help='Output format')
    parser.add_argument('--progressive', action='store_true', help='Enable Progressive Disclosure')
    parser.add_argument('--rdt-depth', type=int, help='RDT reasoning depth (auto if not specified)')
    
    args = parser.parse_args()
    
    recall = MemoryRecall(args.path)
    
    if args.analyze:
        # 分析查詢複雜度
        result = recall.analyze_query(args.analyze)
        import json
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    
    if args.id:
        # 詳細回憶
        result = recall.recall_detailed(args.id, args.privacy)
        if result:
            import json
            if args.format == 'json':
                print(json.dumps(result, ensure_ascii=False, indent=2))
            else:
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
        result = recall.recall(args.query, args.min_confidence, args.privacy, args.progressive, args.rdt_depth)
        import json
        print(json.dumps(result, ensure_ascii=False, indent=2))
        
        if result.get('low_confidence_warning'):
            print(f"\n{result['low_confidence_warning']}")
    
    else:
        # 列出所有
        results = recall.list_all(args.privacy)
        import json
        print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()