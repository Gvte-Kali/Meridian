import os
from urllib.request import Request, urlopen

request = Request(
    "http://127.0.0.1:8765/readyz",
    headers={"Authorization": "Bearer " + os.environ["ENGINE_API_TOKEN"]},
)
with urlopen(request, timeout=6) as response:
    if response.status != 200:
        raise SystemExit(1)
