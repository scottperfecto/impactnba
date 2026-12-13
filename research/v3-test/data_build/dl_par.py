import json,sys,os,time,requests
from concurrent.futures import ThreadPoolExecutor
from pbpstats import HEADERS
D='/tmp/claude-0/s/677346600498/scratchpad/rebuild3/live'
FEED="https://nba-prod-us-east-1-mediaops-stats.s3.amazonaws.com/NBA/liveData/{kind}/{kind}_{gid}.json"
gids=json.load(open('gids_2020s.json'))
S=requests.Session()
def one(g):
    for kind,sub in (("playbyplay","pbp"),("boxscore","game_details")):
        f=f"{D}/{sub}/live_{g}.json"
        if os.path.exists(f): continue
        os.makedirs(os.path.dirname(f),exist_ok=True)
        for k in range(4):
            try:
                r=S.get(FEED.format(kind=kind,gid=g),headers=HEADERS,timeout=30); r.raise_for_status()
                open(f+".tmp","w").write(r.text); os.replace(f+".tmp",f); break
            except Exception as ex:
                if k==3: return (g,repr(ex)[:100])
                time.sleep(2)
    return None
fails=[]; t=time.time()
with ThreadPoolExecutor(8) as ex:
    for i,res in enumerate(ex.map(one,gids)):
        if res: fails.append(res)
        if i%500==0: print(i,len(fails),round(time.time()-t),flush=True)
json.dump(fails,open('dl_fails.json','w')); print('DONE',len(fails),round(time.time()-t),flush=True)
