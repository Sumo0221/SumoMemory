"""
Migrator - 向後相容遷移工具
將舊版 SumoMemory_V2 的 entities.json 遷移到新格式
"""

import json
import shutil
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime


class Migrator:
    """
    遷移器 - 將舊格式遷移到 MindForge 格式
    """
    
    def __init__(self, source_path: str, target_dir: str):
        """
        初始化遷移器
        
        Args:
            source_path: 來源舊版 entities.json 路徑
            target_dir: 目標目錄（會自動分到 raw/ 或 memories/）
        """
        self.source_path = Path(source_path)
        self.target_dir = Path(target_dir)
        
        # 建立目錄結構
        self.raw_dir = self.target_dir / "raw"
        self.memories_dir = self.target_dir / "memories"
        self.schema_dir = self.target_dir / "schema"
        
        for d in [self.raw_dir, self.memories_dir, self.schema_dir]:
            d.mkdir(parents=True, exist_ok=True)
        
        # 遷移統計
        self.stats = {
            "total": 0,
            "migrated": 0,
            "skipped": 0,
            "errors": []
        }
    
    def migrate(self) -> Dict[str, Any]:
        """
        執行遷移
        
        Returns:
            遷移報告
        """
        if not self.source_path.exists():
            return {"error": f"來源檔案不存在: {self.source_path}"}
        
        # 讀取舊版資料
        try:
            with open(self.source_path, 'r', encoding='utf-8') as f:
                old_data = json.load(f)
        except Exception as e:
            return {"error": f"讀取失敗: {e}"}
        
        self.stats["total"] = len(old_data)
        
        # 遷移每個實體
        migrated_entities = {}
        
        for name, entity_data in old_data.items():
            try:
                # 轉換為新格式（Entity.from_dict 會處理向後相容）
                migrated_entity = self._migrate_entity(name, entity_data)
                migrated_entities[name] = migrated_entity
                self.stats["migrated"] += 1
            except Exception as e:
                self.stats["errors"].append(f"{name}: {e}")
                self.stats["skipped"] += 1
        
        # 儲存遷移後的資料
        output_path = self.memories_dir / "entities.json"
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(migrated_entities, f, ensure_ascii=False, indent=2)
        
        # 備份原始檔案到 raw/
        backup_path = self.raw_dir / f"entities_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        shutil.copy2(self.source_path, backup_path)
        
        return {
            "status": "success",
            "output": str(output_path),
            "backup": str(backup_path),
            "stats": self.stats
        }
    
    def _migrate_entity(self, name: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """遷移單個實體"""
        # 基本欄位
        new_entity = {
            "name": name,
            "compiled_truth": data.get("compiled_truth", ""),
            "timeline": data.get("timeline", []),
            "last_updated": data.get("last_updated", ""),
            "update_count": data.get("update_count", 0),
            "metadata": data.get("metadata", {}),
            # 新增 P0 欄位（從 metadata 或預設）
            "sources": data.get("metadata", {}).get("sources", []),
            "confidence": "medium",  # 舊版無此欄位，給預設值
            "verification_status": "pending"  # 舊版無此欄位，給預設值
        }
        
        # 從 timeline 推斷 sources
        if new_entity["timeline"]:
            # 假設時間線事件來自 chat
            new_entity["sources"] = ["migrated_from_timeline"]
            new_entity["confidence"] = "low"  # 遷移的資料降低 confidence
        
        return new_entity
    
    def verify_migration(self) -> bool:
        """驗證遷移結果"""
        output_path = self.memories_dir / "entities.json"
        
        if not output_path.exists():
            print("❌ 遷移輸出檔案不存在")
            return False
        
        try:
            with open(output_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            print(f"✅ 遷移完成：{len(data)} 個實體")
            return True
        except Exception as e:
            print(f"❌ 驗證失敗: {e}")
            return False


def migrate_legacy(source: str, target: str) -> Dict[str, Any]:
    """
    便捷函數：執行遷移
    
    Args:
        source: 來源舊版 entities.json 路徑
        target: 目標目錄
        
    Returns:
        遷移報告
    """
    migrator = Migrator(source, target)
    return migrator.migrate()


# ==================== 測試 ====================

if __name__ == "__main__":
    print("=== Migrator 測試 ===\n")
    
    # 模擬舊版資料
    old_data = {
        "老爺": {
            "name": "老爺",
            "compiled_truth": "老爺是張家的家主",
            "timeline": [
                "2026-04-13: 討論 SumoMemory 改善方向",
                "2026-04-13: 確認 GitHub 上傳 SOP"
            ],
            "last_updated": "2026-04-13",
            "update_count": 2,
            "metadata": {}
        },
        "測試記憶": {
            "name": "測試記憶",
            "compiled_truth": "",
            "timeline": [],
            "last_updated": "2026-04-13",
            "update_count": 0,
            "metadata": {}
        }
    }
    
    # 建立測試檔案
    test_source = "C:/butler_sumo/developing_tools/SumoMemory_MindForge/test_old.json"
    test_target = "C:/butler_sumo/developing_tools/SumoMemory_MindForge/test_output"
    
    with open(test_source, 'w', encoding='utf-8') as f:
        json.dump(old_data, f, ensure_ascii=False, indent=2)
    
    # 執行遷移
    print("執行遷移:")
    result = migrate_legacy(test_source, test_target)
    
    print(f"結果: {result}")
    
    # 清理測試檔案
    import os
    if os.path.exists(test_source):
        os.remove(test_source)
    
    print("\n✅ 測試完成")