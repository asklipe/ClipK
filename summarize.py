import json
import sys

packet = json.load(sys.stdin)["input"]
print(json.dumps({"summary": f"{packet['count']} items / {len(packet['labels'])} labels"}))
