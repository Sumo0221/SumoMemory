# SumoMemory V2 - 多層次記憶系統

## 概述

SumoMemory 是基於三位大師洞見的實體記憶系統：
- **Karpathy**: 「好檢索不如好編纂」
- **Tobi**: 「把找得到做到極致」
- **Garry**: 「Read-Write-Compound」

## 新功能預覽 (V2.1)

### 🔍 混合搜索
- **Keyword 搜索**：BM25 風格的關鍵字匹配
- **Semantic 搜索**：使用 sentence-transformers 的語義向量搜索
- **Hybrid 搜索**：結合 keyword + semantic + entity boosting

### 🌐 REST API
- FastAPI 伺服器
- 簡潔的 HTTP endpoints
- 支援 JSON 格式輸入輸出

---

## 多層次記憶架構

| 層次 | 前綴 | 說明 | 例子 |
|------|------|------|------|
| **User** | `user:` | 用戶長期偏好 | 老爺喜歡簡潔的回覆 |
| **Session** | `session:` | 單次對話上下文 | 今天討論的主題 |
| **Agent** | `agent:` | 蘇茉的系統狀態 | 蘇茉學到了什麼 |

---

## 安裝依賴

```bash
# 核心依賴
pip install fastapi uvicorn pydantic

# 可選：語義搜索（需要下載模型，較慢）
pip install sentence-transformers

# 可選：更好的中文分詞
pip install jieba
```

---

## CLI 使用方式

### 基本指令

```bash
# 記錄用戶偏好 (User Layer)
python sumo_memory.py record --name 老爺 --event "喜歡簡潔的回覆" --type user

# 記錄對話上下文 (Session Layer)
python sumo_memory.py record --name 討論主題 --event "SumoMemory 改善" --type session

# 記錄蘇茉狀態 (Agent Layer)
python sumo_memory.py record --name 蘇茉 --event "學會多層次記憶" --type agent

# 取得實體的 Markdown 輸出
python sumo_memory.py get --name user:老爺
```

### 混合搜索

```bash
# Keyword 搜索（快速，適合精確匹配）
python sumo_memory.py search --query "老爺" --method keyword

# Semantic 搜索（需要 sentence-transformers）
python sumo_memory.py search --query "老爺" --method semantic

# Hybrid 搜索（預設，推薦！）
python sumo_memory.py search --query "老爺" --method hybrid

# 限制返回數量
python sumo_memory.py search --query "老爺" --top 5

# 搜索特定層次
python sumo_memory.py search --query "老爺" --type user
```

### 其他指令

```bash
# 列出特定層次的所有實體
python sumo_memory.py layers --type user

# 列出所有實體
python sumo_memory.py list

# 更新 compiled truth
python sumo_memory.py update --name 老爺 --truth "老爺是張家家主"
```

---

## REST API 使用方式

### 啟動伺服器

```bash
# 預設 localhost:8000
python api.py

# 指定端口
python api.py --port 8080

# 指定資料路徑
python api.py --storage ./my_entities.json
```

### API Endpoints

| Method | Endpoint | 說明 |
|--------|----------|------|
| GET | `/health` | 健康檢查 |
| GET | `/entities` | 列出所有實體 |
| GET | `/entities?layer=user` | 列出特定層次實體 |
| GET | `/entity/{name}` | 取得實體詳情 |
| POST | `/record` | 記錄事件 |
| POST | `/update` | 更新 compiled truth |
| POST | `/search` | 搜索實體 |

### API 範例

```bash
# 健康檢查
curl http://localhost:8000/health

# 列出所有實體
curl http://localhost:8000/entities

# 取得實體詳情
curl http://localhost:8000/entity/user:老爺

# 記錄事件
curl -X POST http://localhost:8000/record \
  -H "Content-Type: application/json" \
  -d '{"entity_name": "老爺", "event": "討論新功能", "layer": "user"}'

# 搜索（Hybrid）
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query": "老爺", "method": "hybrid", "top_k": 5}'

# 搜索（Keyword）
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query": "老爺", "method": "keyword"}'
```

### Swagger 文件

啟動伺服器後訪問：`http://localhost:8000/docs`

---

## 資料結構

每個實體包含：
- **compiled_truth**: 當前最佳論述
- **timeline**: 只增不刪的證據鏈
- **layer**: 記憶層次 (user/session/agent)
- **metadata**: 額外元資料

---

## 向後相容

舊版本的實體沒有 `layer` 欄位，系統會自動從名稱前綴推斷層次：
- `user:*` → user 層次
- `session:*` → session 層次
- 其他 → agent 層次
