# SumoMemory V3.1 - RDT 增強版

## 概述

SumoMemory 是基於三位大師洞見的實體記憶系統：
- **Karpathy**: 「好檢索不如好編纂」
- **Tobi**: 「把找得到做到極致」
- **Garry**: 「Read-Write-Compound」

## 新功能 (V3.1) - RDT 循環推理

### 🔄 動態推理深度
- **簡單查詢** (depth=2): 直接關鍵字匹配
- **中等查詢** (depth=4-8): 加入實體關聯擴展
- **複雜查詢** (depth=16): 因果鏈推理 + 多跳探索

### 🌐 多方向探索
- **實體展開**: 從查詢中的實體擴展到相關實體
- **Atoms 關聯**: 透過原子事實找相關記憶
- **時間關聯**: 找同時期的相關記憶
- **因果鏈推理**: 多跳 BFS 搜索因果關係

---

## 安裝依賴

```bash
pip install fastapi uvicorn pydantic
```

---

## CLI 使用方式

### 基本指令

```bash
# 記錄記憶
python memory_store.py --content "蘇茉學會了新技能" --source "自我學習"

# 回溯記憶（自動 RDT）
python memory_recall.py --query "蘇茉 技能"

# 分析查詢複雜度
python memory_recall.py --analyze "蘇茉為什麼這麼聰明"
```

### RDT 參數

```bash
# 指定推理深度
python memory_recall.py --query "分析" --rdt-depth 16

# 啟用 Progressive Disclosure
python memory_recall.py --query "蘇茉" --progressive

# 隱私過濾
python memory_recall.py --query "老爺" --privacy internal
```

---

## 輸出格式

```json
{
  "query": "蘇茉 技能",
  "count": 3,
  "rdt": {
    "depth_used": 8,
    "complexity": "moderate",
    "reasoning_type": "associative",
    "needs_multi_hop": true,
    "multi_hop_results": 2
  },
  "results": [...]
}
```

---

## 隱私等級

| 等級 | 標記 | 說明 |
|------|------|------|
| 公開 | 🔓public | 可對外分享 |
| 內部 | 📍internal | 蘇茉家族內部 |
| 私人 | 🔒private | 張家機密 |

---

## 向後相容

V3.1 完全向後相容 V3.0：
- 相同的資料結構
- 相同的 CLI 介面
- 自動升級舊資料

---

## V3.0 功能（延續）

- **Atoms**: 自動拆分原子事實
- **Confidence**: 信心分數評估
- **Unknown Gaps**: 識別未知缺口
- **Progressive Disclosure**: 三層 Progressive Disclosure