#!/usr/bin/env python
"""
SumoMemory V2 CLI Entry
Usage: python sumo_memory.py [command] [options]
"""

import sys
import os
from pathlib import Path

# Add current directory to path
sys.path.insert(0, str(Path(__file__).parent))

from entities import EntityManager, get_entity_manager, SearchMethod


def main():
    import argparse
    
    parser = argparse.ArgumentParser(
        description="SumoMemory V2 - Entity-based Memory System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # === 多層次記憶 (User → Session → Agent) ===
  
  # Record user preference (user layer)
  python sumo_memory.py record --name 老爺 --event "喜歡簡潔回覆" --type user
  
  # Record session context (session layer)
  python sumo_memory.py record --name 討論主題 --event "SumoMemory 改善" --type session
  
  # Record agent state (agent layer)
  python sumo_memory.py record --name 蘇茉 --event "學會多層次記憶" --type agent

  # Update compiled truth
  python sumo_memory.py update --name 老爺 --truth "老爺是張家家主"

  # Get entity as markdown
  python sumo_memory.py get --name 老爺
  
  # === 混合搜索 (新功能!) ===
  
  # Keyword 搜索
  python sumo_memory.py search --query 老爺 --method keyword
  
  # Semantic 搜索 (需要 sentence-transformers)
  python sumo_memory.py search --query 老爺 --method semantic
  
  # Hybrid 搜索 (預設，推薦!)
  python sumo_memory.py search --query 老爺 --method hybrid
  
  # 限制返回數量
  python sumo_memory.py search --query 老爺 --top 5
  
  # Search specific layer
  python sumo_memory.py search --query 老爺 --type user

  # List entities by layer
  python sumo_memory.py layers --type user

  # List all entities
  python sumo_memory.py list
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Commands')
    
    # Record command
    record_parser = subparsers.add_parser('record', help='Record an event to an entity')
    record_parser.add_argument('--name', required=True, help='Entity name')
    record_parser.add_argument('--event', required=True, help='Event description')
    record_parser.add_argument('--type', '--layer', dest='layer', default='agent', 
                          choices=['user', 'session', 'agent'],
                          help='Memory layer: user/session/agent (default: agent)')
    record_parser.add_argument('--storage', help='Storage path (optional)')
    
    # Daily maintenance command (for HEARTBEAT.md)
    daily_parser = subparsers.add_parser('daily', help='Run daily Read-Write-Compound maintenance')
    daily_parser.add_argument('--storage', help='Storage path (optional)')
    
    # Update command
    update_parser = subparsers.add_parser('update', help='Update compiled truth')
    update_parser.add_argument('--name', required=True, help='Entity name')
    update_parser.add_argument('--truth', required=True, help='New truth content')
    update_parser.add_argument('--storage', help='Storage path (optional)')
    
    # Get command
    get_parser = subparsers.add_parser('get', help='Get entity as markdown')
    get_parser.add_argument('--name', required=True, help='Entity name')
    get_parser.add_argument('--storage', help='Storage path (optional)')
    
    # Search command (updated with method parameter)
    search_parser = subparsers.add_parser('search', help='Search entities')
    search_parser.add_argument('--query', required=True, help='Search query')
    search_parser.add_argument('--method', default='hybrid',
                          choices=['keyword', 'semantic', 'hybrid'],
                          help='Search method: keyword/semantic/hybrid (default: hybrid)')
    search_parser.add_argument('--type', '--layer', dest='layer', default=None,
                          choices=['user', 'session', 'agent', 'all'],
                          help='Filter by layer: user/session/agent/all (default: all)')
    search_parser.add_argument('--top', '--limit', dest='top_k', type=int, default=10,
                          help='Max results to return (default: 10)')
    search_parser.add_argument('--storage', help='Storage path (optional)')
    
    # List by layer command
    layer_list_parser = subparsers.add_parser('layers', help='List entities by layer')
    layer_list_parser.add_argument('--type', '--layer', dest='layer', required=True,
                             choices=['user', 'session', 'agent'],
                             help='Layer to list')
    layer_list_parser.add_argument('--storage', help='Storage path (optional)')
    
    # List command
    list_parser = subparsers.add_parser('list', help='List all entities')
    list_parser.add_argument('--storage', help='Storage path (optional)')
    
    args = parser.parse_args()
    
    # Default storage path (handle both commands that have storage and those that don't)
    storage_path = getattr(args, 'storage', None) or str(Path(__file__).parent / "entities.json")
    
    # Create manager
    manager = EntityManager(storage_path)
    
    if args.command == 'record':
        manager.record_event(args.name, args.event, args.layer)
        print(f"[OK] Event recorded for '{args.name}' (layer: {args.layer})")
    
    elif args.command == 'update':
        manager.update_truth(args.name, args.truth)
        print(f"[OK] Truth updated for '{args.name}'")
    
    elif args.command == 'get':
        print(manager.to_markdown(args.name))
    
    elif args.command == 'search':
        layer = args.layer if args.layer != 'all' else None
        results = manager.search(args.query, method=args.method, layer=layer, top_k=args.top_k)
        print(f"Found {len(results)} results (method: {args.method}):")
        for r in results:
            print(f"  - {r.name} [score: {r.score:.2f}, layer: {r.layer}, matched: {r.matched_on}]")
    
    elif args.command == 'layers':
        results = manager.list_by_layer(args.layer)
        print(f"Found {len(results)} {args.layer} entities:")
        for name in results:
            print(f"  - {name}")
    
    elif args.command == 'list':
        entities = manager.list_entities()
        print(f"Total {len(entities)} entities:")
        for name in entities:
            print(f"  - {name}")
    
    elif args.command == 'daily':
        from entities import ReadWriteCompoundLoop
        rwc = ReadWriteCompoundLoop(manager)
        result = rwc.run()
        print(f"[OK] Daily maintenance completed: {result}")
    
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
