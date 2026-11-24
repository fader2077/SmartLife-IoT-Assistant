"""Send one dashboard intent (same controller as Discord/voice) for tests.
Usage: py tools\\act.py '{"intent":"light","color":"red"}'
       py tools\\act.py text 我想聽點輕鬆的音樂
"""
import sys
import json
import urllib.request

if sys.argv[1] == "text":
    body = {"intent": "text", "text": " ".join(sys.argv[2:])}
else:
    body = json.loads(sys.argv[1])
req = urllib.request.Request("http://127.0.0.1:5000/api/action",
                             data=json.dumps(body).encode(),
                             headers={"Content-Type": "application/json"})
print(urllib.request.urlopen(req).read().decode())
