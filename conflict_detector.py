"""
Conflict Detector - 矛盾偵測器
P1: 在 ingest 時檢查衝突，若衝突標記為 disputed
"""

import re
from typing import List, Dict, Tuple, Optional, Set
from dataclasses import dataclass
from difflib import SequenceMatcher


@dataclass
class ConflictResult:
    """矛盾偵測結果"""
    has_conflict: bool
    conflict_type: str  # exact|similar|contradictory
    matching_records: List[str]
    similarity_score: float
    details: str


class ConflictDetector:
    """
    矛盾偵測器 - 檢查新記憶是否與現有記憶衝突
    """
    
    # 相似度閾值
    SIMILARITY_THRESHOLD = 0.85
    
    # 矛盾關鍵詞對（用於語意矛盾檢測）
    CONTRADICTION_PAIRS = [
        # 時間矛盾
        (r"昨天|今日|明日", r"昨天|今日|明日"),
        # 肯定/否定矛盾
        (r"是|有|在", r"不是|沒有|不在"),
        (r"會|能|可以", r"不會|不能|不可以"),
        # 數量矛盾
        (r"一個|一個", r"兩個|兩個"),
    ]
    
    def __init__(self, similarity_threshold: float = None):
        """
        初始化矛盾偵測器
        
        Args:
            similarity_threshold: 相似度閾值 (預設 0.85)
        """
        self.similarity_threshold = similarity_threshold or self.SIMILARITY_THRESHOLD
        self.known_records: Dict[str, str] = {}  # id -> content
    
    def register_record(self, record_id: str, content: str) -> None:
        """註冊已知記憶（用於後續衝突檢查）"""
        self.known_records[record_id] = content
    
    def load_records(self, records: List[Dict]) -> None:
        """從記錄列表載入記憶"""
        for record in records:
            if "id" in record and "content" in record:
                self.register_record(record["id"], record["content"])
    
    def check_conflict(self, new_content: str, exclude_ids: List[str] = None) -> ConflictResult:
        """
        檢查新記憶是否與已註冊的記憶衝突
        
        Args:
            new_content: 新記憶內容
            exclude_ids: 排除的記憶 ID 列表
            
        Returns:
            ConflictResult - 矛盾偵測結果
        """
        exclude_set = set(exclude_ids or [])
        
        best_match = None
        best_score = 0.0
        best_type = "none"
        
        for record_id, existing_content in self.known_records.items():
            if record_id in exclude_set:
                continue
            
            # 1. 精確匹配檢查
            if new_content.strip() == existing_content.strip():
                return ConflictResult(
                    has_conflict=True,
                    conflict_type="exact",
                    matching_records=[record_id],
                    similarity_score=1.0,
                    details="完全相同的記憶已存在"
                )
            
            # 2. 相似度檢查
            similarity = self._calculate_similarity(new_content, existing_content)
            
            if similarity > best_score:
                best_score = similarity
                best_match = record_id
                best_type = "similar" if similarity >= self.similarity_threshold else "none"
        
        # 如果相似度超過閾值，視為衝突
        if best_score >= self.similarity_threshold and best_match:
            return ConflictResult(
                has_conflict=True,
                conflict_type=best_type,
                matching_records=[best_match],
                similarity_score=best_score,
                details=f"與記憶 {best_match} 高度相似 (相似度: {best_score:.2f})"
            )
        
        # 3. 語意矛盾檢查
        contradiction = self._check_contradiction(new_content)
        if contradiction:
            return ConflictResult(
                has_conflict=True,
                conflict_type="contradictory",
                matching_records=[],
                similarity_score=0.0,
                details=contradiction
            )
        
        return ConflictResult(
            has_conflict=False,
            conflict_type="none",
            matching_records=[],
            similarity_score=0.0,
            details="未發現衝突"
        )
    
    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """計算文字相似度"""
        # 移除標點和空白後比較
        t1 = re.sub(r'\s+', '', text1.lower())
        t2 = re.sub(r'\s+', '', text2.lower())
        
        if not t1 or not t2:
            return 0.0
        
        return SequenceMatcher(None, t1, t2).ratio()
    
    def _check_contradiction(self, content: str) -> Optional[str]:
        """檢查語意矛盾"""
        content_lower = content.lower()
        
        for pattern1, pattern2 in self.CONTRADICTION_PAIRS:
            # 檢查是否同時存在矛盾詞
            has_positive = bool(re.search(pattern1, content_lower))
            has_negative = bool(re.search(pattern2, content_lower))
            
            # 簡化的矛盾檢測：檢查是否同時提到相反的概念
            contradictions = [
                ("有", "沒有"), ("在", "不在"), ("是", "不是"),
                ("會", "不會"), ("能", "不能"), ("可以", "不可以"),
                ("正確", "錯誤"), ("真", "假"), ("真實", "虛假")
            ]
            
            for pos, neg in contradictions:
                if pos in content_lower and neg in content_lower:
                    return f"發現語意矛盾: 同時存在 '{pos}' 和 '{neg}'"
        
        return None
    
    def clear(self) -> None:
        """清除已註冊的記憶"""
        self.known_records.clear()


class SmartConflictDetector(ConflictDetector):
    """
    智慧矛盾偵測器 - 增強版本
    支援 entity_ref 分組、tag 分類、Confidence 權重
    """
    
    def __init__(self, similarity_threshold: float = None):
        super().__init__(similarity_threshold)
        self.records_by_entity: Dict[str, List[str]] = {}  # entity -> record_ids
        self.records_by_tag: Dict[str, List[str]] = {}  # tag -> record_ids
    
    def register_record(self, record_id: str, content: str, 
                        entity_ref: str = None, tags: List[str] = None) -> None:
        """註冊記憶（包含 entity 和 tag 索引）"""
        super().register_record(record_id, content)
        
        # 建立 entity 索引
        if entity_ref:
            if entity_ref not in self.records_by_entity:
                self.records_by_entity[entity_ref] = []
            self.records_by_entity[entity_ref].append(record_id)
        
        # 建立 tag 索引
        if tags:
            for tag in tags:
                if tag not in self.records_by_tag:
                    self.records_by_tag[tag] = []
                self.records_by_tag[tag].append(record_id)
    
    def check_entity_conflicts(self, new_content: str, entity_ref: str, 
                              exclude_ids: List[str] = None) -> ConflictResult:
        """檢查與同一實體的記憶是否有衝突"""
        exclude_set = set(exclude_ids or [])
        
        if entity_ref not in self.records_by_entity:
            return ConflictResult(
                has_conflict=False,
                conflict_type="none",
                matching_records=[],
                similarity_score=0.0,
                details=f"實體 '{entity_ref}' 尚無記憶"
            )
        
        entity_records = self.records_by_entity[entity_ref]
        matching_ids = [rid for rid in entity_records if rid not in exclude_set]
        
        if not matching_ids:
            return ConflictResult(
                has_conflict=False,
                conflict_type="none",
                matching_records=[],
                similarity_score=0.0,
                details="無需排除的記錄"
            )
        
        # 只檢查同一實體的記憶
        similar_records = []
        for record_id in matching_ids:
            existing_content = self.known_records.get(record_id, "")
            similarity = self._calculate_similarity(new_content, existing_content)
            
            if similarity >= self.similarity_threshold:
                similar_records.append(record_id)
        
        if similar_records:
            return ConflictResult(
                has_conflict=True,
                conflict_type="similar",
                matching_records=similar_records,
                similarity_score=1.0,
                details=f"與實體 '{entity_ref}' 的 {len(similar_records)} 個記憶高度相似"
            )
        
        return ConflictResult(
            has_conflict=False,
            conflict_type="none",
            matching_records=[],
            similarity_score=0.0,
            details=f"實體 '{entity_ref}' 無衝突"
        )


# ==================== 測試 ====================

if __name__ == "__main__":
    print("=== ConflictDetector 測試 ===\n")
    
    # 初始化偵測器
    detector = SmartConflictDetector()
    
    # 註冊現有記憶
    print("1. 註冊現有記憶:")
    detector.register_record(
        "mem_001", 
        "老爺是張家的家主",
        entity_ref="老爺",
        tags=["身份", "家庭"]
    )
    detector.register_record(
        "mem_002",
        "老爺住在台灣新竹",
        entity_ref="老爺",
        tags=["位置", "住處"]
    )
    print("   已註冊 2 個記憶")
    
    # 測試 2: 檢查完全相同
    print("\n2. 檢查完全相同:")
    result = detector.check_conflict("老爺是張家的家主")
    print(f"   結果: {result.has_conflict}, 類型: {result.conflict_type}")
    
    # 測試 3: 檢查高度相似
    print("\n3. 檢查高度相似:")
    result = detector.check_conflict("老爺是張家之主")
    print(f"   結果: {result.has_conflict}, 類型: {result.conflict_type}, 相似度: {result.similarity_score:.2f}")
    
    # 測試 4: 檢查無衝突
    print("\n4. 檢查無衝突:")
    result = detector.check_conflict("老爺喜歡寫程式")
    print(f"   結果: {result.has_conflict}, 類型: {result.conflict_type}")
    
    # 測試 5: 實體特定檢查
    print("\n5. 實體特定檢查:")
    result = detector.check_entity_conflicts("老爺住在台北", "老爺")
    print(f"   結果: {result.has_conflict}, 類型: {result.conflict_type}")
    print(f"   詳情: {result.details}")
    
    print("\n✅ 測試完成")