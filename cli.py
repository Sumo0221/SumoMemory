"""
MindForge CLI - 整合所有模組的 CLI 入口
"""

import sys
import os
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from memory_record import MemoryRecord, MemoryStore
from entity_manager import EntityManager, get_entity_manager
from conflict_detector import SmartConflictDetector


def main():
    import argparse
    
    parser = argparse.ArgumentParser(
        description="SumoMemory MindForge - 借鏡優化版本",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
範例:
  # 記錄新記憶（含 source/confidence）
  python cli.py record --content "老爺討論新功能" --source "telegram://msg/123" --source-type chat --confidence high

  # 列出所有記憶
  python cli.py list

  # 檢查矛盾
  python cli.py check --content "老爺是張家家主" --entity 老爺

  # 管理實體
  python cli.py entity --name 老爺 --event "討論新功能"

  # 驗證狀態統計
  python cli.py status
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='指令')
    
    # Record command - 記錄新記憶
    record_parser = subparsers.add_parser('record', help='記錄新記憶')
    record_parser.add_argument('--content', required=True, help='記憶內容')
    record_parser.add_argument('--source', required=True, help='來源 URL')
    record_parser.add_argument('--source-type', default='manual', 
                              choices=['url', 'chat', 'manual', 'api', 'file'],
                              help='來源類型')
    record_parser.add_argument('--confidence', default='medium',
                              choices=['high', 'medium', 'low', 'unverified'],
                              help='可信度')
    record_parser.add_argument('--entity', help='關聯實體')
    record_parser.add_argument('--tags', help='標籤（逗號分隔）')
    record_parser.add_argument('--storage', help='儲存路徑')
    
    # List command - 列出記憶
    list_parser = subparsers.add_parser('list', help='列出所有記憶')
    list_parser.add_argument('--storage', help='儲存路徑')
    list_parser.add_argument('--confidence', choices=['high', 'medium', 'low', 'unverified'],
                            help='按可信度篩選')
    list_parser.add_argument('--status', choices=['verified', 'pending', 'disputed'],
                            help='按驗證狀態篩選')
    
    # Check command - 矛盾檢查
    check_parser = subparsers.add_parser('check', help='檢查矛盾')
    check_parser.add_argument('--content', required=True, help='要檢查的內容')
    check_parser.add_argument('--entity', help='關聯實體')
    check_parser.add_argument('--source', help='新記憶來源')
    
    # Entity command - 實體管理
    entity_parser = subparsers.add_parser('entity', help='管理實體')
    entity_parser.add_argument('--name', required=True, help='實體名稱')
    entity_parser.add_argument('--event', help='記錄事件')
    entity_parser.add_argument('--truth', help='更新編纂真理')
    entity_parser.add_argument('--source', help='來源')
    entity_parser.add_argument('--confidence', default='medium',
                              choices=['high', 'medium', 'low', 'unverified'])
    entity_parser.add_argument('--storage', help='實體儲存路徑')
    
    # Status command - 驗證狀態
    status_parser = subparsers.add_parser('status', help='驗證狀態統計')
    status_parser.add_argument('--storage', help='實體儲存路徑')
    
    # Migrate command - 遷移舊版
    migrate_parser = subparsers.add_parser('migrate', help='遷移舊版資料')
    migrate_parser.add_argument('--source', required=True, help='舊版 entities.json')
    migrate_parser.add_argument('--target', required=True, help='目標目錄')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    # 執行指令
    if args.command == 'record':
        # 建立記憶記錄
        tags = args.tags.split(',') if args.tags else []
        
        record = MemoryRecord(
            content=args.content,
            source=args.source,
            source_type=args.source_type,
            confidence=args.confidence,
            verification_status="pending",
            entity_ref=args.entity,
            tags=tags
        )
        
        # 儲存
        storage_path = args.storage or str(Path(__file__).parent / "raw" / "memories.json")
        store = MemoryStore(storage_path)
        store.add(record)
        
        print(f"✅ 已記錄記憶: {record.id}")
        print(f"   內容: {record.content[:50]}...")
        print(f"   來源: {record.source_type} ({record.source})")
        print(f"   可信度: {record.confidence}")
    
    elif args.command == 'list':
        storage_path = args.storage or str(Path(__file__).parent / "raw" / "memories.json")
        store = MemoryStore(storage_path)
        
        records = store.list_all()
        
        # 篩選
        if args.confidence:
            records = [r for r in records if r.confidence == args.confidence]
        if args.status:
            records = [r for r in records if r.verification_status == args.status]
        
        print(f"共 {len(records)} 條記憶:")
        for r in records:
            status_emoji = {"verified": "✅", "pending": "⏳", "disputed": "⚠️"}
            print(f"  [{r.confidence.upper()}] {r.content[:40]}...")
            print(f"         {status_emoji.get(r.verification_status, '')} {r.verification_status}")
    
    elif args.command == 'check':
        # 矛盾檢查
        storage_path = str(Path(__file__).parent / "raw" / "memories.json")
        store = MemoryStore(storage_path)
        
        # 初始化偵測器
        detector = SmartConflictDetector()
        
        # 載入現有記憶
        records_data = [r.to_dict() for r in store.list_all()]
        for r in records_data:
            detector.register_record(
                r["id"], r["content"], 
                entity_ref=r.get("entity_ref"), 
                tags=r.get("tags", [])
            )
        
        # 檢查
        if args.entity:
            result = detector.check_entity_conflicts(args.content, args.entity)
        else:
            result = detector.check_conflict(args.content)
        
        if result.has_conflict:
            print(f"⚠️ 發現衝突: {result.conflict_type}")
            print(f"   {result.details}")
            if result.matching_records:
                print(f"   相關記憶: {result.matching_records}")
        else:
            print(f"✅ 無衝突")
    
    elif args.command == 'entity':
        storage_path = args.storage or str(Path(__file__).parent / "memories" / "entities.json")
        manager = EntityManager(storage_path)
        
        if args.event:
            manager.record_event(args.name, args.event, 
                              source=args.source or "", source_type="manual")
            print(f"✅ 已記錄事件到 '{args.name}'")
        
        if args.truth:
            manager.update_truth(args.name, args.truth,
                               source=args.source or "", confidence=args.confidence)
            print(f"✅ 已更新真理給 '{args.name}'")
        
        if not args.event and not args.truth:
            print(manager.to_markdown(args.name))
    
    elif args.command == 'status':
        storage_path = args.storage or str(Path(__file__).parent / "memories" / "entities.json")
        manager = EntityManager(storage_path)
        
        summary = manager.get_verification_summary()
        
        print("📊 驗證狀態統計:")
        print(f"   ✅ Verified: {summary.get('verified', 0)}")
        print(f"   ⏳ Pending: {summary.get('pending', 0)}")
        print(f"   ⚠️ Disputed: {summary.get('disputed', 0)}")
    
    elif args.command == 'migrate':
        from migrator import migrate_legacy
        
        result = migrate_legacy(args.source, args.target)
        
        if "error" in result:
            print(f"❌ 遷移失敗: {result['error']}")
        else:
            print(f"✅ 遷移完成")
            print(f"   輸出: {result['output']}")
            print(f"   備份: {result['backup']}")
            print(f"   統計: {result['stats']}")


if __name__ == "__main__":
    main()