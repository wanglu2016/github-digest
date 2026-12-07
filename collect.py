"""Collect public GitHub activity, without LLM calls or dependencies."""
import argparse, json, os, time, urllib.request, urllib.error
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

ROOT=Path(__file__).resolve().parent
UTC=timezone.utc
def stamp(t): return t.isoformat().replace('+00:00','Z')
def parse(t): return datetime.fromisoformat(t.replace('Z','+00:00'))

def api(path):
    headers={'Accept':'application/vnd.github+json','User-Agent':'github-following-digest'}
    token=os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')
    if token: headers['Authorization']='Bearer '+token
    req=urllib.request.Request('https://api.github.com'+path,headers=headers)
    for i in range(3):
        try:
            with urllib.request.urlopen(req,timeout=30) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (429,500,502,503,504) or (e.code==403 and e.headers.get('Retry-After')):
                time.sleep(min(60,int(e.headers.get('Retry-After','5'))*(i+1))); continue
            raise
    raise RuntimeError('API retry limit: '+path)

def pages(path, max_pages, cutoff=None):
    for page in range(1,max_pages+1):
        items=api(f'{path}?per_page=100&page={page}')
        if not isinstance(items,list): raise ValueError('Unexpected API response')
        yield from items
        if len(items)<100 or (cutoff and items and parse(items[-1]['created_at'])<cutoff): return

def normalize(e, actor):
    typ=e['type']; p=e.get('payload') or {}; repo=e.get('repo',{}).get('name')
    if typ=='CreateEvent' and p.get('ref_type')=='repository': kind='new_repo'
    elif typ=='WatchEvent' and p.get('action')=='started': kind='star'
    elif typ=='ForkEvent': kind='fork'
    elif typ=='ReleaseEvent' and p.get('action')=='published': kind='release'
    elif typ=='PushEvent': kind='push'
    elif typ=='PullRequestEvent' and p.get('action')=='closed' and p.get('pull_request',{}).get('merged'): kind='merged_pr'
    else: return None
    if not repo or '/' not in repo: return None
    result={'id':str(e['id']),'actor':actor,'repo':repo,'type':kind,'at':e['created_at']}
    if kind=='release': result['detail']=p.get('release',{}).get('tag_name')
    if kind=='merged_pr': result['detail']=p.get('pull_request',{}).get('title')
    if kind=='fork': result['detail']=p.get('forkee',{}).get('full_name')
    if kind=='push': result['detail']=p.get('ref')
    return result

WEIGHTS={'new_repo':6,'release':5,'star':4,'fork':3,'merged_pr':2,'push':1}

def rank(events, cutoff):
    groups=defaultdict(list)
    for e in events:
        if parse(e['at'])>=cutoff: groups[e['repo'].lower()].append(e)
    result=[]
    for _,es in groups.items():
        es.sort(key=lambda e:e['at'],reverse=True)
        actors=sorted({e['actor'] for e in es}); kinds=sorted({e['type'] for e in es})
        score=max(WEIGHTS[k] for k in kinds)+min(4,len(actors)-1)+min(2,len(kinds)-1)
        result.append({'repo':es[0]['repo'],'url':'https://github.com/'+es[0]['repo'],'score':score,'actors':actors,'types':kinds,'last_activity':es[0]['at'],'event_count':len(es),'evidence':es[:8]})
    return sorted(result,key=lambda x:(x['score'],x['last_activity'],x['repo']),reverse=True)

def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True); tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8'); tmp.replace(path)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--user',default=os.getenv('DIGEST_USER','wanglu2016')); p.add_argument('--days',type=int,default=10); p.add_argument('--top',type=int,default=25); args=p.parse_args()
    now=datetime.now(UTC); cutoff=now-timedelta(days=max(10,args.days)); data=ROOT/'data'; archive=data/'events.json'
    old=json.loads(archive.read_text()) if archive.exists() else []
    events={e['id']:e for e in old if parse(e['at'])>=now-timedelta(days=30)}
    names=[x['login'] for x in pages('/users/'+quote(args.user,safe='')+'/following',1000)]
    errors=[]; capped=[]; success=[]
    for actor in names:
        count=0; oldest=None
        try:
            for event in pages('/users/'+quote(actor,safe='')+'/events/public',3,cutoff):
                count+=1; oldest=parse(event['created_at'])
                if oldest<cutoff: continue
                e=normalize(event,actor)
                if e: events[e['id']]=e
            if count>=300 and oldest and oldest>=cutoff: capped.append(actor)
            success.append(actor)
        except Exception as ex:
            errors.append({'actor':actor,'error':str(ex)})
    name_set={n.lower() for n in names}
    current=[e for e in events.values() if e['actor'].lower() in name_set]
    write(archive,sorted(events.values(),key=lambda e:e['at'],reverse=True))
    meta={'generated_at':stamp(now),'user':args.user,'following_count':len(names),'successful_count':len(success),'errors':errors,'possibly_truncated_users':capped,'note':'Public events only; API can lag and caps per-user history. Scores prioritize event types, not project quality.'}
    for days,label in [(1,'daily'),(args.days,'ten-day' if args.days==10 else 'period')]:
        start=now-timedelta(days=days); candidates=rank(current,start)
        write(data/(label+'.json'),{**meta,'window_start':stamp(start),'days':days,'candidate_count':len(candidates),'candidates':candidates[:args.top]})
    print(json.dumps(meta,ensure_ascii=False)); print('Saved candidate digests.')
    if errors and not success: raise SystemExit('All user activity requests failed')

if __name__=='__main__': main()
