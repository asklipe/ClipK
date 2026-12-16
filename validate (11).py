import json
import sys

value = json.load(sys.stdin)["input"]
print(json.dumps({"accepted": value == 43, "value": value}))
