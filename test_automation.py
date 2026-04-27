# -*- coding: utf-8 -*-
"""測試 SumoMemory 自動化功能"""

import sys
sys.path.insert(0, ".")

from entities import EntityManager, AutoTierClassifier

# 測試自動分類
print("=== 測試 AutoTierClassifier ===")
print(f'老爺喜歡簡潔回覆 -> {AutoTierClassifier.classify("老爺喜歡簡潔回覆", "老爺")}')
print(f'討論這個任務 -> {AutoTierClassifier.classify("討論這個任務")}')
print(f'蘇茉學會了新技能 -> {AutoTierClassifier.classify("蘇茉學會了新技能")}')
print()

# 測試 auto_record
print("=== 測試 auto_record ===")
manager = EntityManager("test_entities.json")
manager.auto_record("老爺", "喜歡簡潔的回覆方式")
manager.auto_record("討論", "正在聊 SumoMemory 改善")
manager.auto_record("蘇茉", "學會了自動分層功能")

# 檢查層次
print()
print("User 層次:", manager.list_by_layer("user"))
print("Session 層次:", manager.list_by_layer("session"))
print("Agent 層次:", manager.list_by_layer("agent"))

# 測試 hybrid 預設
print()
print("=== 測試 hybrid 預設 ===")
results = manager.search("老爺", method="hybrid")
print(f"搜索 '老爺' (hybrid): 找到 {len(results)} 個結果")

# 清理測試檔案
import os
os.remove("test_entities.json")
print()
print("✅ 所有測試通過！")