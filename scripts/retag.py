"""Re-run the caption tagging rules over every saved item (used after tagger.py changes)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from tagger import tag  # noqa: E402

ITEMS = Path(__file__).resolve().parent.parent / "data" / "items.json"
if not ITEMS.exists():
    print("no saved items yet")
    sys.exit(0)
data = json.loads(ITEMS.read_text())
for item in data["items"]:
    item.update(tag(item.get("caption", "")))
ITEMS.write_text(json.dumps(data, ensure_ascii=False, indent=0))
print(f"re-tagged {len(data['items'])} items")
