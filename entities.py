"""
SumoMemory V2 - Entity Module
根據三位大師洞見改善的實體系統

Karpathy: 「好檢索不如好編纂」
Tobi: 「把找得到做到極致」
Garry: 「Read-Write-Compound」
"""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field, asdict
from enum import Enum


class SearchMethod(Enum):
    """搜索方法"""
    KEYWORD = "keyword"      # 關鍵字匹配
    SEMANTIC = "semantic"    # 語義向量搜索
    HYBRID = "hybrid"        # 混合搜索 (keyword + semantic + entity boosting)


@dataclass
class SearchResult:
    """搜索結果"""
    name: str
    score: float
    layer: str
    matched_on: str  # keyword, semantic, entity_boost


@dataclass
class Entity:
    """
    實體頁面 - 包含 Compiled Truth + Timeline 結構
    
    多層次記憶架構:
    - user:xxx → User 層次（用戶長期偏好）
    - session:xxx → Session 層次（單次對話上下文）
    - agent:xxx → Agent 層次（蘇茉的系統狀態）
    """
    name: str
    compiled_truth: str = ""
    timeline: List[str] = field(default_factory=list)
    last_updated: str = ""
    update_count: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
    layer: str = "agent"  # 層次: user, session, agent (預設 agent)
    
    def __post_init__(self):
        if not self.last_updated:
            self.last_updated = datetime.now().strftime("%Y-%m-%d")
    
    def add_to_timeline(self, event: str) -> None:
        """只增不刪的時間線新增"""
        timestamp = datetime.now().strftime("%Y-%m-%d")
        timeline_entry = f"{timestamp}: {event}"
        
        # 避免重複
        if timeline_entry not in self.timeline:
            self.timeline.append(timeline_entry)
            self.update_count += 1
            self.last_updated = datetime.now().strftime("%Y-%m-%d")
    
    def update_compiled_truth(self, new_truth: str) -> None:
        """更新編纂後的最佳論述（避免重複和污染）"""
        if not new_truth:
            return
        
        # 🧹 過濾 markdown 語法，避免汙染 compiled truth
        clean_truth = self._clean_markdown(new_truth)
        if not clean_truth:
            return
        
        # 檢查是否已存在（避免重複累積）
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
    
    def _clean_markdown(self, text: str) -> str:
        """清除 markdown 語法，只保留純文字"""
        # 移除 frontmatter ---
        text = re.sub(r'^---.*?---', '', text, flags=re.DOTALL)
        # 移除標題 # ##
        text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
        # 移除粗體 **text**
        text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
        # 移除斜體 *text*
        text = re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)', r'\1', text)
        # 移除程式碼 `code`
        text = re.sub(r'`([^`]+)`', r'\1', text)
        # 移除連結 [text](url)
        text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
        # 移除圖片 ![alt](url)
        text = re.sub(r'!\[([^\]]*)\]\([^)]+\)', '', text)
        # 移除列表標記 - 或 *
        text = re.sub(r'^[\-\*]\s+', '', text, flags=re.MULTILINE)
        # 移除水平線 ---
        text = re.sub(r'^---+$', '', text, flags=re.MULTILINE)
        
        return text.strip()
    
    def to_dict(self) -> Dict[str, Any]:
        """轉換為字典"""
        return asdict(self)
    
    def get_layer_prefix(self) -> str:
        """取得層次前綴"""
        layer_map = {"user": "[U]", "session": "[S]", "agent": "[A]"}
        return layer_map.get(self.layer, "[A]")
    
    def to_markdown(self) -> str:
        """轉換為 Markdown 格式"""
        timeline_md = "\n".join(f"- {event}" for event in self.timeline) if self.timeline else "無"
        
        layer_label = {"user": "User (用戶偏好)", "session": "Session (對話上下文)", "agent": "Agent (蘇茉狀態)"}.get(self.layer, f"Agent ({self.layer})")
        
        return f"""# {self.name} {self.get_layer_prefix()}

## Layer: {layer_label}

## Compiled Truth（當前最佳論述）
{self.compiled_truth or '尚無編纂內容'}

## Timeline（只增不刪的證據鏈）
{timeline_md}

## Metadata
- last_updated: {self.last_updated}
- update_count: {self.update_count}
"""
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Entity':
        """從字典建立實體（向後相容）"""
        # 向後相容：舊資料沒有 layer 欄位，預設為 agent
        layer = data.get('layer')
        if not layer:
            # 從名稱前綴推斷層次（向後相容）
            name = data.get('name', '')
            if name.startswith('user:'):
                layer = 'user'
            elif name.startswith('session:'):
                layer = 'session'
            else:
                layer = 'agent'
        
        return cls(
            name=data.get('name', ''),
            compiled_truth=data.get('compiled_truth', ''),
            timeline=data.get('timeline', []),
            last_updated=data.get('last_updated', ''),
            update_count=data.get('update_count', 0),
            metadata=data.get('metadata', {}),
            layer=layer
        )
    
    def get_searchable_text(self) -> str:
        """取得可搜索的文本內容"""
        parts = [self.name, self.compiled_truth] + self.timeline
        return " ".join(parts)


class AutoTierClassifier:
    """
    自動分層分類器
    根據內容自動判斷應該放在哪個層次
    """
    
    # 關鍵字對應表
    USER_KEYWORDS = [
        # 老爺偏好
        "喜歡", "討厭", "偏好", "討厭", "想要", "不想要", "習慣",
        # 家人資訊
        "夫人", "少爺", "小姐", "爸爸", "媽媽", "老公", "老婆",
        "年齡", "生日", "職業", "興趣", "專長",
        # 用戶設定
        "設定", "偏好", "語言", "時區", "通知",
    ]
    
    SESSION_KEYWORDS = [
        # 對話上下文
        "討論", "聊", "說", "問", "回答", "現在", "今天",
        "這個", "那個", "之前", "剛才", "等一下",
        # 任務相關
        "幫我", "請幫", "處理", "完成", "做好",
        "檔案", "任務", "工作", "項目",
    ]
    
    AGENT_KEYWORDS = [
        # 蘇茉系統狀態
        "蘇茉", "系統", "狀態", "記憶", "學習",
        "技能", "功能", "改善", "優化", "更新",
        "錯誤", "bug", "修復", "版本",
    ]
    
    @classmethod
    def classify(cls, content: str, entity_name: str = "") -> str:
        """
        自動分類層次
        
        Args:
            content: 內容描述
            entity_name: 實體名稱（可選）
            
        Returns:
            層次: "user", "session", 或 "agent"
        """
        content_lower = content.lower()
        name_lower = entity_name.lower() if entity_name else ""
        
        # 計算各層次的匹配分數
        user_score = 0
        session_score = 0
        agent_score = 0
        
        # 檢查實體名稱
        if any(kw in name_lower for kw in ["老爺", "夫人", "少爺", "小姐", "用戶"]):
            user_score += 5
        if any(kw in name_lower for kw in ["蘇茉", "系統", "agent"]):
            agent_score += 5
        
        # 檢查內容關鍵字
        for kw in cls.USER_KEYWORDS:
            if kw in content_lower:
                user_score += 1
        
        for kw in cls.SESSION_KEYWORDS:
            if kw in content_lower:
                session_score += 1
        
        for kw in cls.AGENT_KEYWORDS:
            if kw in content_lower:
                agent_score += 1
        
        # 根據分數決定層次
        max_score = max(user_score, session_score, agent_score)
        
        if max_score == 0:
            # 預設為 agent 層次
            return "agent"
        elif user_score == max_score:
            return "user"
        elif session_score == max_score:
            return "session"
        else:
            return "agent"


class EntityManager:
    """
    實體管理器 - 處理實體的建立、讀取、更新、刪除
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
            self.storage_path = Path(__file__).parent / "entities.json"
        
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
    
    def record_event(self, entity_name: str, event: str, layer: str = "agent") -> None:
        """
        為實體記錄事件（自動更新 timeline）
        
        Args:
            entity_name: 實體名稱
            event: 事件描述
            layer: 層次 (user/session/agent)
        """
        # 自動添加層次前綴
        full_name = f"{layer}:{entity_name}" if ":" not in entity_name else entity_name
        
        # 如果名稱已存在但層次不同，需要區分
        entity = self.get_or_create(full_name)
        
        # 設定層次
        if hasattr(entity, 'layer'):
            entity.layer = layer
        elif not getattr(entity, 'layer', None):
            entity.layer = layer
        
        entity.add_to_timeline(event)
        self.save()
    
    def auto_record(self, entity_name: str, event: str, suggested_layer: str = None) -> str:
        """
        自動分層記錄 - 根據內容自動判斷層次
        
        Args:
            entity_name: 實體名稱
            event: 事件描述
            suggested_layer: 建議的層次（可選，如果有則優先使用）
            
        Returns:
            實際使用的層次
        """
        # 如果有建議層次，直接使用
        if suggested_layer and suggested_layer in ("user", "session", "agent"):
            layer = suggested_layer
        else:
            # 自動分類
            layer = AutoTierClassifier.classify(event, entity_name)
        
        self.record_event(entity_name, event, layer)
        print(f"[AUTO] Classified as {layer} layer")
        return layer
    
    def update_truth(self, entity_name: str, new_truth: str) -> None:
        """
        更新實體的最佳論述
        
        Args:
            entity_name: 實體名稱
            new_truth: 新論述
        """
        entity = self.get_or_create(entity_name)
        entity.update_compiled_truth(new_truth)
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
    
    # ==================== 混合搜索系統 ====================
    
    def _get_tokenizer(self):
        """取得分詞器"""
        try:
            import jieba
            return jieba.lcut_for_search
        except ImportError:
            return lambda x: x.split()
    
    def _keyword_search(self, query: str, layer: str = None) -> List[SearchResult]:
        """
        關鍵字搜索 - BM25 風格的匹配
        
        Args:
            query: 搜索關鍵字
            layer: 可選，過濾層次
            
        Returns:
            搜索結果列表
        """
        results = []
        query_lower = query.lower()
        query_tokens = query_lower.split()
        tokenizer = self._get_tokenizer()
        
        for name, entity in self.entities.items():
            entity_layer = getattr(entity, 'layer', 'agent')
            if layer and entity_layer != layer:
                continue
            
            # 計算匹配分數
            score = 0.0
            matched_on = []
            
            # 1. 名稱精確匹配（最高權重）
            name_lower = name.lower()
            if query_lower in name_lower:
                score += 10.0
                matched_on.append("name_exact")
            else:
                # 2. 名稱分詞匹配
                name_tokens = tokenizer(name_lower)
                for qt in query_tokens:
                    for nt in name_tokens:
                        if qt in nt or nt in qt:
                            score += 3.0
                            if "name" not in matched_on:
                                matched_on.append("name")
            
            # 3. compiled_truth 匹配
            truth_lower = entity.compiled_truth.lower()
            for qt in query_tokens:
                if qt in truth_lower:
                    count = truth_lower.count(qt)
                    score += 2.0 * min(count, 3)  # 限制最大貢獻
                    if "truth" not in matched_on:
                        matched_on.append("truth")
            
            # 4. timeline 匹配
            for event in entity.timeline:
                event_lower = event.lower()
                for qt in query_tokens:
                    if qt in event_lower:
                        score += 1.0
                        if "timeline" not in matched_on:
                            matched_on.append("timeline")
            
            if score > 0:
                results.append(SearchResult(
                    name=name,
                    score=score,
                    layer=entity_layer,
                    matched_on="+".join(matched_on) if matched_on else "keyword"
                ))
        
        return results
    
    def _semantic_search(self, query: str, layer: str = None, top_k: int = 10) -> List[SearchResult]:
        """
        語義搜索 - 使用 sentence-transformers
        
        需要安裝: pip install sentence-transformers
        
        Args:
            query: 搜索查詢
            layer: 可選，過濾層次
            top_k: 返回結果數量
            
        Returns:
            搜索結果列表
        """
        try:
            from sentence_transformers import SentenceTransformer, util
        except ImportError:
            print("⚠️ sentence-transformers 未安裝，回退到 keyword search")
            return self._keyword_search(query, layer)
        
        if not hasattr(self, '_sbert_model'):
            print("載入 Sentence Transformer 模型...")
            self._sbert_model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
        
        # 對查詢進行編碼
        query_embedding = self._sbert_model.encode(query, convert_to_tensor=True)
        
        # 準備所有實體的文本
        entity_texts = []
        entity_names = []
        
        for name, entity in self.entities.items():
            entity_layer = getattr(entity, 'layer', 'agent')
            if layer and entity_layer != layer:
                continue
            
            entity_texts.append(entity.get_searchable_text())
            entity_names.append(name)
        
        if not entity_texts:
            return []
        
        # 批量編碼
        corpus_embeddings = self._sbert_model.encode(entity_texts, convert_to_tensor=True)
        
        # 計算相似度
        cos_scores = util.cos_sim(query_embedding, corpus_embeddings)[0]
        
        # 取得 top-k 結果
        results = []
        scores = cos_scores.cpu().tolist()
        
        for idx, score in enumerate(scores):
            if score > 0.1:  # 閾值
                name = entity_names[idx]
                entity = self.entities[name]
                layer_val = getattr(entity, 'layer', 'agent')
                results.append(SearchResult(
                    name=name,
                    score=score * 10.0,  # 標準化到類似 keyword search 的範圍
                    layer=layer_val,
                    matched_on="semantic"
                ))
        
        # 按分數排序
        results.sort(key=lambda x: x.score, reverse=True)
        return results[:top_k]
    
    def _entity_boosting(self, results: List[SearchResult], query: str) -> List[SearchResult]:
        """
        實體 boosting - 對人名、地點等實體加權
        
        Args:
            results: 現有搜索結果
            query: 搜索查詢
            
        Returns:
            加權後的結果
        """
        # 常見實體類型 pattern
        entity_patterns = [
            r'^[A-Za-z]+$',  # 英文名
            r'^[\u4e00-\u9fff]{2,4}$',  # 中文名（2-4字）
            r'(老師|老爺|夫人|少爷|小姐|先生|女士)$',  # 稱謂
            r'(公司|機構|組織|學校|醫院)$',  # 組織
            r'(市|省|縣|區|鎮|國)$',  # 地點
        ]
        
        query_lower = query.lower()
        
        for result in results:
            entity = self.entities.get(result.name)
            if not entity:
                continue
            
            name = entity.name
            
            # 1. 完整名稱完全匹配 Boost
            if query_lower == name.lower():
                result.score += 15.0
                result.matched_on += "+entity_boost"
            
            # 2. 實體類型 pattern matching Boost
            for pattern in entity_patterns:
                if re.search(pattern, name):
                    result.score *= 1.2  # 20% boost
                    result.matched_on += "+entity_type"
                    break
            
            # 3. 高頻實體 Boost（根據 update_count）
            if entity.update_count > 5:
                result.score *= 1.1
                result.matched_on += "+frequent"
            
            # 4. 最近更新 Boost
            try:
                last_date = datetime.strptime(entity.last_updated, "%Y-%m-%d")
                days_old = (datetime.now() - last_date).days
                if days_old < 7:  # 7天內
                    result.score *= 1.15
                    result.matched_on += "+recent"
            except:
                pass
        
        # 重新排序
        results.sort(key=lambda x: x.score, reverse=True)
        return results
    
    def search(
        self, 
        query: str, 
        method: str = "hybrid",
        layer: str = None,
        top_k: int = 10
    ) -> List[SearchResult]:
        """
        混合搜索主方法
        
        Args:
            query: 搜索關鍵字
            method: 搜索方法 (keyword/semantic/hybrid)
            layer: 可選，過濾層次
            top_k: 返回結果數量
            
        Returns:
            搜索結果列表
        """
        method = SearchMethod(method)
        
        if method == SearchMethod.KEYWORD:
            results = self._keyword_search(query, layer)
        elif method == SearchMethod.SEMANTIC:
            results = self._semantic_search(query, layer, top_k)
        else:  # HYBRID
            # 合併 keyword 和 semantic 結果
            keyword_results = self._keyword_search(query, layer)
            semantic_results = self._semantic_search(query, layer, top_k)
            
            # 合併並去重
            seen = {}
            for r in keyword_results:
                seen[r.name] = r
            for r in semantic_results:
                if r.name in seen:
                    # 合併分數
                    seen[r.name].score = max(seen[r.name].score, r.score)
                    seen[r.name].matched_on += "+semantic"
                else:
                    seen[r.name] = r
            
            results = list(seen.values())
            results.sort(key=lambda x: x.score, reverse=True)
        
        # 應用 entity boosting（hybrid 模式或 keyword 模式）
        if method in (SearchMethod.HYBRID, SearchMethod.KEYWORD):
            results = self._entity_boosting(results, query)
        
        return results[:top_k]
    
    # 向後相容：舊的簡單 search 方法
    def search_simple(self, query: str, layer: str = None) -> List[str]:
        """簡單搜索（向後相容）"""
        results = self.search(query, method=SearchMethod.KEYWORD, layer=layer)
        return [r.name for r in results]
    
    def list_by_layer(self, layer: str) -> List[str]:
        """
        列出特定層次的所有實體
        
        Args:
            layer: 層次 (user/session/agent)
            
        Returns:
            該層次的實體名稱列表
        """
        results = []
        for name, entity in self.entities.items():
            entity_layer = getattr(entity, 'layer', 'agent')
            if entity_layer == layer:
                results.append(name)
        return results


# ==================== Read-Write-Compound 迴圈 ====================

class ReadWriteCompoundLoop:
    """
    Read-Write-Compound 迴圈 - Garry Tan 概念
    每天自動執行，讓知識庫變聰明
    """
    
    def __init__(self, entity_manager: EntityManager):
        self.entity_manager = entity_manager
    
    def run(self) -> Dict[str, Any]:
        """
        執行 Read-Write-Compound 迴圈
        
        Returns:
            執行結果報告
        """
        results = {
            "timestamp": datetime.now().isoformat(),
            "entities_read": 0,
            "truths_compiled": 0,
            "events_added": 0
        }
        
        # Read: 讀取所有實體
        entities = self.entity_manager.list_entities()
        results["entities_read"] = len(entities)
        
        print(f"[READ] Reading {len(entities)} entities")
        
        # Write: 編纂新知識 (這裡是簡化的邏輯)
        for name in entities:
            entity = self.entity_manager.get_entity(name)
            if entity:
                # 檢查是否需要編纂
                if entity.update_count > 0 and not entity.compiled_truth:
                    # 如果有事件但沒有 compiled truth，自動產生
                    first_event = entity.timeline[0] if entity.timeline else ""
                    if first_event:
                        auto_truth = f"根據 {first_event} 的記錄，這是一個重要的发展。"
                        self.entity_manager.update_truth(name, auto_truth)
                        results["truths_compiled"] += 1
                        print(f"[WRITE] Compiled truth for {name}")
                
                results["events_added"] += len(entity.timeline)
        
        # Compound: 複合知識（在這裡可以做更多智慧處理）
        print(f"[COMPOUND] Completed for {len(entities)} entities")
        
        return results


# ==================== 工廠函數 ====================

def get_entity_manager(storage_path: str = None) -> EntityManager:
    """取得實體管理器"""
    return EntityManager(storage_path=storage_path)


# ==================== 測試 ====================

if __name__ == "__main__":
    print("=== SumoMemory V2 測試 ===\n")
    
    # 建立測試實體管理器
    manager = get_entity_manager("C:/butler_sumo/developing_tools/SumoMemory_V2/entities.json")
    
    # 測試 1: 建立實體並記錄事件
    print("\n1. 測試記錄事件:")
    manager.record_event("老爺", "討論 SumoMemory 改善方向")
    manager.record_event("老爺", "確認 GitHub 上傳 SOP（含律師檢查）")
    
    # 測試 2: 更新 compiled truth
    print("\n2. 測試更新真理:")
    manager.update_truth("老爺", "老爺是張家的家主")
    manager.update_truth("老爺", "主要使用 Telegram 與蘇茉溝通")
    
    # 測試 3: 列出實體
    print("\n3. 所有實體:")
    for name in manager.list_entities():
        print(f"   - {name}")
    
    # 測試 4: 輸出 Markdown
    print("\n4. 老爺的 Entity Page:")
    print(manager.to_markdown("老爺"))
    
    # 測試 5: 混合搜索
    print("\n5. 測試混合搜索:")
    results = manager.search("老爺", method="hybrid")
    for r in results:
        print(f"   - {r.name} (score: {r.score:.2f}, matched: {r.matched_on})")
    
    # 測試 6: Read-Write-Compound
    print("\n6. 執行 Read-Write-Compound:")
    rwc = ReadWriteCompoundLoop(manager)
    result = rwc.run()
    print(f"   結果: {result}")
