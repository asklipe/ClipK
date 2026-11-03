import json
import sys

request = json.load(sys.stdin)
value = request["input"]
if not isinstance(value, int) or isinstance(value, bool):
    raise SystemExit("esperado inteiro")
print(json.dumps({"accepted": value > 0, "value": value}))
