"""清理 entities.json 的污染"""
import json
import re
import sys

# Set output to ASCII to avoid encoding issues
sys.stdout.reconfigure(encoding='ascii', errors='replace')

def clean_text(text):
    if not text:
        return ''
    text = re.sub(r'^---.*?---', '', text, flags=re.DOTALL)
    text = re.sub(r'^---+$', '', text, flags=re.MULTILINE)
    text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
    text = re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)', r'\1', text)
    text = re.sub(r'^[\-\*]\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
    text = text.replace('|', '')
    text = re.sub(r'^[a-z_]+:\s*.*$', '', text, flags=re.MULTILINE)
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    return '\n'.join(lines)

def clean_timeline(timeline):
    if not timeline:
        return []
    cleaned = []
    for item in timeline:
        item = item.replace('|', '').strip()
        if item and item not in cleaned:
            cleaned.append(item)
    return cleaned

try:
    json_path = 'C:/butler_sumo/developing_tools/SumoMemory_V2/entities.json'
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    new_data = {}
    for name, entity in data.items():
        new_entity = {
            'name': name,
            'compiled_truth': clean_text(entity.get('compiled_truth', '')),
            'timeline': clean_timeline(entity.get('timeline', [])),
            'last_updated': entity.get('last_updated', ''),
            'update_count': entity.get('update_count', 0),
            'metadata': entity.get('metadata', {})
        }
        new_data[name] = new_entity

    out_path = 'C:/butler_sumo/developing_tools/SumoMemory_V2/entities.json'
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(new_data, f, ensure_ascii=False, indent=2)

    print('DONE - cleaned entities.json')
except Exception as e:
    print(f'Error: {e}')