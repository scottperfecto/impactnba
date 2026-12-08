"""Which past seasons have NBA.com play-by-play files the pbpstats live loader can read? Tries 3 games per season."""
import json, collections
from pbpstats.client import Client
client = Client({"dir": "/tmp/pbp", "Possessions": {"source": "web", "data_provider": "live"}})
out = {}
for y in range(1996, 2023):
    season = f"{y}-{str(y + 1)[2:]}"; yy = str(y)[2:]; res = []
    for n in (1, 400, 900):
        gid = f"002{yy}{n:05d}"
        try: res.append(len(client.Game(gid).possessions.items))
        except Exception as ex: res.append(type(ex).__name__)
    out[season] = res; print(season, res, flush=True)
json.dump(out, open("probe/history_check.json", "w"), indent=1)
