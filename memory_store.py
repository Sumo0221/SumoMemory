"""
SumoMemory V3 - MindForge 借鏡方案
新增欄位：atoms, unknown_gaps, confidence, last_verified
自動呼叫 LLM 拆分 atoms
"""

import json
import os
import uuid
import asyncio
from datetime import datetime
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field, asdict

# === MindForge 新增資料結構 ===

@dataclass
class Atom:
    """原子事實 - 單一可驗證的事實"""
    text: str
    source: str = ""
    confidence: float = 1.0
    atom_id: str = ""  # 🔗 Citation ID 格式：atom_xxx（xxx 是 8 字元 hex）
    
    def __post_init__(self):
        if not self.atom_id:
            import uuid
            self.atom_id = f"atom_{uuid.uuid4().hex[:8]}"
    
    def to_dict(self) -> Dict[str, Any]:
        return {"text": self.text, "source": self.source, "confidence": self.confidence, "atom_id": self.atom_id}


# === Privacy Tags ===
# 🔒private - 張家內部機密（老爺/夫人個資、財務）
# 📍internal - 蘇茉家族內部（系統設定、流程）
# 🔓public - 公開資訊（可對外分享）

PRIVACY_TAGS = ["🔒private", "📍internal", "🔓public"]

def get_default_privacy(content: str) -> str:
    """根據內容自動判斷 privacy 等級"""
    content_lower = content.lower()
    
    # 🔒private：包含敏感關鍵字
    private_keywords = ["密碼", "password", "信用卡", " credit card", "帳號", "account", 
                        "財務", "financial", "收入", "salary", "銀行", "bank",
                        "身份證", "id card", "個資", "personal info"]
    if any(kw in content_lower for kw in private_keywords):
        return "🔒private"
    
    # 📍internal：包含系統關鍵字
    internal_keywords = ["系統", "system", "設定", "setting", "config", "api", 
                        "token", "金鑰", "key", "密鑰", "secret", "流程", "流程"]
    if any(kw in content_lower for kw in internal_keywords):
        return "📍internal"
    
    # 預設為 public
    return "🔓public"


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
    
    def __post_init__(self):
        if not self.id:
            self.id = f"mem_{uuid.uuid4().hex[:8]}"
        if not self.timestamp:
            self.timestamp = datetime.now().strftime("%Y-%m-%d")
        if not self.last_verified:
            self.last_verified = self.timestamp
        # 自動判斷 privacy（如果沒設定）
        if self.privacy not in PRIVACY_TAGS:
            self.privacy = get_default_privacy(self.content)
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MemoryRecord':
        # 向後相容：舊資料沒有 privacy 欄位時給預設值
        if "privacy" not in data:
            data["privacy"] = "🔓public"
        # 👇 向後相容：確保舊 atoms 有 atom_id
        if "atoms" in data:
            data["atoms"] = ensure_atom_ids(data["atoms"])
        return cls(**data)


# === LLM Atom 拆分器 ===

async def call_llm_atom_extractor(content: str, source: str = "") -> List[Dict[str, Any]]:
    """呼叫 LLM 將內容拆分為 atoms"""
    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI()
        
        prompt = f"""請將以下內容拆分為多個原子事實（atoms）。每個 atom 應當是獨立的、可驗證的事實。

內容：{content}

請以 JSON 陣列格式回覆，每個 atom 包含：
- text: 原子事實文字
- source: 來源（如果沒有請填 "直接推斷"）
- confidence: 信心分數 0.0-1.0

範例格式：
[{{"text": "...", "source": "...", "confidence": 0.95}}]

請直接回覆 JSON，不要其他說明文字。"""
        
        response = await client.chat.completions.create(
            model="minimax-M2.5",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3
        )
        
        import re
        json_str = response.choices[0].message.content
        # 提取 JSON 陣列
        match = re.search(r'\[.*\]', json_str, re.DOTALL)
        if match:
            atoms = json.loads(match.group())
            # 🔗 為每個 atom 加上 atom_id
            atoms = ensure_atom_ids(atoms)
            return atoms
    except Exception as e:
        print(f"[ATOM_EXTRACTOR] LLM 呼叫失敗: {e}")
    
    # Fallback: 建立單一 atom
    return [{
        "text": content, 
        "source": source or "直接推斷", 
        "confidence": 0.5,
        "atom_id": f"atom_{uuid.uuid4().hex[:8]}"
    }]


def ensure_atom_ids(atoms: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """確保每個 atom 都有 atom_id"""
    for atom in atoms:
        if "atom_id" not in atom or not atom["atom_id"]:
            atom["atom_id"] = f"atom_{uuid.uuid4().hex[:8]}"
    return atoms


async def call_llm_confidence_scorer(atoms: List[Dict[str, Any]]) -> float:
    """呼叫 LLM 評估整體信心分數"""
    if not atoms:
        return 0.5
    
    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI()
        
        atom_texts = "\n".join([a.get("text", "") for a in atoms])
        
        prompt = f"""請根據以下原子事實的來源���靠度和數量，評估整體信心分數。

原子事實：
{atom_texts}

請回覆一個 0.0-1.0 之間的信心分數（只需要一個數字）。"""
        
        response = await client.chat.completions.create(
            model="minimax-M2.5",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=10
        )
        
        import re
        content = response.choices[0].message.content
        match = re.search(r'0?\.?\d+', content)
        if match:
            score = float(match.group())
            return min(1.0, max(0.0, score))
    except Exception as e:
        print(f"[CONFIDENCE_SCORER] LLM 呼叫失敗: {e}")
    
    # Fallback: 平均 atoms 信心
    if atoms:
        avg = sum(a.get("confidence", 0.5) for a in atoms) / len(atoms)
        return avg
    
    return 0.5


def identify_unknown_gaps(content: str, atoms: List[Dict[str, Any]]) -> List[str]:
    """識別還不知道什麼（基於關鍵字推斷）"""
    gaps = []
    
    # 簡單的問句關鍵字檢測
    import re
    questions = re.findall(r'[^.]*\?', content)
    
    for q in questions:
        if any(kw in q.lower() for kw in ["如何", "為什麼", "什麼原因", "多少", "哪裡", "誰"]):
            gaps.append(q.strip())
    
    # 如果信心分數低，推斷需要更多資訊
    if not atoms or len(atoms) < 2:
        gaps.append("缺乏足夠的來源資訊")
    
    return gaps[:5]  # 最多 5 個


# === 儲存管理器 ===

class MemoryStore:
    """記憶儲存管理器"""
    
    def __init__(self, storage_path: str = None):
        if storage_path:
            self.storage_path = storage_path
        else:
            base = os.path.dirname(os.path.abspath(__file__))
            self.storage_path = os.path.join(base, "memories.json")
        
        os.makedirs(os.path.dirname(self.storage_path), exist_ok=True)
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
    
    def save(self) -> None:
        """儲存到 JSON"""
        data = {mem_id: mem.to_dict() for mem_id, mem in self.memories.items()}
        
        with open(self.storage_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        print(f"[SAVED] {len(self.memories)} memories")
    
    async def store(self, content: str, source: str = "", auto_extract_atoms: bool = True, privacy: str = None, return_tokens: bool = False) -> Any:
        """
        儲存記憶（自動拆分 atoms）
        
        Args:
            content: 記憶內容
            source: 來源 URL/檔案
            auto_extract_atoms: 是否自動呼叫 LLM 拆分 atoms
            privacy: Privacy Tag (🔒private/📍internal/🔓public)，預設自動判斷
            return_tokens: 是否回傳 token 成本資訊
            
        Returns:
            memory_id (default) 或 dict with tokens (return_tokens=True)
        """
        # 建立記錄
        mem = MemoryRecord(content=content, source=source, privacy=privacy or get_default_privacy(content))
        
        # 自動拆分 atoms
        if auto_extract_atoms:
            atoms = await call_llm_atom_extractor(content, source)
            mem.atoms = atoms
        
        # 評估信心分數
        if mem.atoms:
            mem.confidence = await call_llm_confidence_scorer(mem.atoms)
        
        # 識別未知缺口
        mem.unknown_gaps = identify_unknown_gaps(content, mem.atoms)
        
        # 儲存
        self.memories[mem.id] = mem
        self.save()
        
        # 📊 Token 成本追蹤
        write_tokens = len(content) // 4
        if mem.atoms:
            for atom in mem.atoms:
                write_tokens += len(atom.get("text", "")) // 4
        
        if return_tokens:
            return {
                "memory_id": mem.id,
                "token_summary": {
                    "read_tokens": 0,  # write 沒有 read 消耗
                    "write_tokens": write_tokens,
                    "total_tokens": write_tokens
                }
            }
        
        return mem.id
    
    def get(self, memory_id: str) -> Optional[MemoryRecord]:
        """取得記憶"""
        return self.memories.get(memory_id)
    
    def list_all(self) -> List[str]:
        """列出所有記憶 ID"""
        return list(self.memories.keys())


# === CLI ===

async def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="SumoMemory Store")
    parser.add_argument('--content', required=True, help='Memory content')
    parser.add_argument('--source', help='Source URL/file')
    parser.add_argument('--path', help='Storage path')
    parser.add_argument('--no-atom', action='store_true', help='Disable auto atom extraction')
    
    args = parser.parse_args()
    
    store = MemoryStore(args.path)
    memory_id = await store.store(args.content, args.source, not args.no_atom)
    print(f"[OK] Stored: {memory_id}")


if __name__ == "__main__":
    asyncio.run(main())