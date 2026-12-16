import json
import sys

value = json.load(sys.stdin)["input"]
print(json.dumps({"accepted": isinstance(value, int) and not isinstance(value, bool) and value > 0, "value": value}))
