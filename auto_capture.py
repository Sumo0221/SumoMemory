#!/usr/bin/env python
"""
SumoMemory Auto Capture - Phase 2
自動將 session-memory hook 的輸出寫入 SumoMemory
"""

import os
import json
import time
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any


# === 配置 ===
SUMO_MEMORY_DIR = r"C:\butler_sumo\tools\SumoMemory"
MEMORIES_FILE = os.path.join(SUMO_MEMORY_DIR, "memories.json")
WATCH_INTERVAL = 5  # 秒


def load_memories() -> Dict[str, Any]:
    """載入現有記憶"""
    if os.path.exists(MEMORIES_FILE):
        try:
            with open(MEMORIES_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            pass
    return {}


def save_memories(memories: Dict[str, Any]) -> None:
    """儲存記憶"""
    with open(MEMORIES_FILE, 'w', encoding='utf-8') as f:
        json.dump(memories, f, ensure_ascii=False, indent=2)


def generate_memory_id(content: str, timestamp: str) -> str:
    """產生記憶 ID"""
    raw = f"{timestamp}:{content[:100]}"
    return hashlib.md5(raw.encode()).hexdigest()[:12]


def extract_session_metadata(content: str) -> Dict[str, str]:
    """從 session memory 檔案中提取元資料"""
    metadata = {
        "session_key": "",
        "session_id": "",
        "source": ""
    }
    
    lines = content.split("\n")
    for line in lines:
        if "**Session Key**:" in line:
            metadata["session_key"] = line.split("**Session Key**:")[1].strip()
        elif "**Session ID**:" in line:
            metadata["session_id"] = line.split("**Session ID**:")[1].strip()
        elif "**Source**:" in line:
            metadata["source"] = line.split("**Source**:")[1].strip()
    
    return metadata


def capture_memory_file(filepath: str, silent: bool = True) -> bool:
    """
    將 session memory 檔案寫入 SumoMemory
    
    Args:
        filepath: session memory 檔案路徑
        silent: 是否安靜模式（不輸出）
    
    Returns:
        是否成功
    """
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        if not content.strip():
            return False
        
        # 提取元資料
        metadata = extract_session_metadata(content)
        
        # 檢查是否已經處理過（用 filename 作為唯一標記）
        filename = os.path.basename(filepath)
        memories = load_memories()
        
        # 檢查是否已存在
        for mem_id, mem_data in memories.items():
            if mem_data.get("source", "").endswith(filename):
                if not silent:
                    print(f"[SKIP] Already captured: {filename}")
                return False
        
        # 產生新記憶
        timestamp = datetime.now().isoformat()
        memory_id = generate_memory_id(content, timestamp)
        
        # 清理 content（移除標題部分，只保留對話）
        clean_content = content
        if "## Conversation Summary" in content:
            parts = content.split("## Conversation Summary")
            if len(parts) > 1:
                clean_content = parts[1].strip()
        
        new_memory = {
            "id": memory_id,
            "content": clean_content[:1000],  # 限制長度
            "atoms": [
                {
                    "text": f"Session from {metadata.get('source', 'unknown')}",
                    "source": metadata.get("session_key", "session-memory"),
                    "confidence": 0.9
                }
            ],
            "entities": [],
            "keywords": ["session", metadata.get("source", "unknown")],
            "unknown_gaps": [],
            "confidence": 0.9,
            "source": f"session-memory hook: {filename}",
            "timestamp": timestamp,
            "last_verified": timestamp,
            "privacy": "📍internal"  # 預設 internal（蘇茉家族內部）
        }
        
        # 寫入 SumoMemory
        memories[memory_id] = new_memory
        save_memories(memories)
        
        if not silent:
            print(f"[CAPTURED] {filename} -> SumoMemory (id: {memory_id})")
        
        return True
        
    except Exception as e:
        if not silent:
            print(f"[ERROR] Failed to capture {filepath}: {e}")
        return False


def find_workspace_memory_dir() -> Optional[str]:
    """找到 workspace memory 目錄"""
    # 檢查多個可能的位置
    possible_paths = [
        os.path.expanduser("~/.openclaw/workspace_main/memory"),
        os.path.expanduser("~/.openclaw/workspace/main/memory"),
        os.path.join(os.path.expanduser("~"), ".openclaw", "workspace_main", "memory"),
    ]
    
    for path in possible_paths:
        if os.path.exists(path):
            return path
    
    return None


def watch_memory_dir(silent: bool = True) -> None:
    """監控 memory 目錄並自動捕獲新檔案"""
    memory_dir = find_workspace_memory_dir()
    
    if not memory_dir:
        print("[WARN] Cannot find workspace memory directory")
        return
    
    print(f"[WATCH] Monitoring: {memory_dir}")
    
    # 追蹤已處理的檔案
    processed_files = set()
    
    # 初始掃描
    for f in os.listdir(memory_dir):
        if f.endswith(".md"):
            processed_files.add(f)
    
    while True:
        try:
            # 檢查新檔案
            for f in os.listdir(memory_dir):
                if f.endswith(".md") and f not in processed_files:
                    filepath = os.path.join(memory_dir, f)
                    capture_memory_file(filepath, silent)
                    processed_files.add(f)
            
            time.sleep(WATCH_INTERVAL)
        except KeyboardInterrupt:
            print("\n[STOP] Stopped watching")
            break
        except Exception as e:
            print(f"[ERROR] Watch error: {e}")
            time.sleep(WATCH_INTERVAL)


def capture_latest_session(silent: bool = True) -> bool:
    """捕獲最新的 session memory 檔案"""
    memory_dir = find_workspace_memory_dir()
    
    if not memory_dir or not os.path.exists(memory_dir):
        if not silent:
            print("[WARN] Memory directory not found")
        return False
    
    # 找到最新的 .md 檔案
    md_files = [f for f in os.listdir(memory_dir) if f.endswith(".md")]
    
    if not md_files:
        if not silent:
            print("[INFO] No session memory files found")
        return False
    
    # 按修改時間排序
    md_files.sort(key=lambda f: os.path.getmtime(os.path.join(memory_dir, f)), reverse=True)
    latest_file = md_files[0]
    
    filepath = os.path.join(memory_dir, latest_file)
    return capture_memory_file(filepath, silent)


# === CLI ===

def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="SumoMemory Auto Capture")
    parser.add_argument('--watch', action='store_true', help='Watch memory directory')
    parser.add_argument('--capture', action='store_true', help='Capture latest session')
    parser.add_argument('--file', help='Capture specific file')
    parser.add_argument('--verbose', action='store_true', help='Verbose output')
    
    args = parser.parse_args()
    
    silent = not args.verbose
    
    if args.watch:
        watch_memory_dir(silent)
    elif args.capture:
        capture_latest_session(silent)
    elif args.file:
        capture_memory_file(args.file, silent)
    else:
        # 預設：嘗試捕獲最新
        capture_latest_session(silent)


if __name__ == "__main__":
    main()