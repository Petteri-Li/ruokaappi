import asyncio, json, base64, re, sys, os, time
GAP=float(os.environ.get('GAP','0'))
from playwright.async_api import async_playwright
import os
URL=os.environ.get('BASE_URL','http://localhost:8765/index.html')
CORS={'access-control-allow-origin':'*','access-control-allow-headers':'authorization,content-type,accept,x-github-api-version','access-control-allow-methods':'GET,PUT,OPTIONS'}
class Mock:
    def __init__(s,private=True): s.files={'README.md':('x',1)}; s.n=1; s.private=private; s.hook=None; s.puts=0; s.auth=set(); s.last=0
    def sha(s): s.n+=1; return f'sha{s.n}'
    def put(s,p,text): s.files[p]=(text,s.sha())
    async def handler(s,route):
        rq=route.request; u=rq.url
        if rq.method=='OPTIONS': return await route.fulfill(status=204,headers=CORS)
        s.auth.add(rq.headers.get('authorization'))
        path=u.split('api.github.com')[1].split('?')[0]
        def js(o,st=200): return route.fulfill(status=st,headers={**CORS,'content-type':'application/json'},body=json.dumps(o))
        if path=='/repos/me/ruokadata': return await js({'private':s.private,'permissions':{'push':True}})
        if path.endswith('/git/trees/main'):
            tree=[{'path':p,'type':'blob','sha':v[1]} for p,v in s.files.items()]
            await js({'tree':tree})
            if s.hook: h=s.hook; s.hook=None; h()
            return
        m=re.match(r'/repos/me/ruokadata/contents/(.+)',path)
        if m:
            p=m.group(1)
            from urllib.parse import unquote; p=unquote(p)
            if rq.method=='GET':
                if p not in s.files: return await js({'message':'Not Found'},404)
                t,sh=s.files[p]; return await js({'sha':sh,'content':base64.b64encode(t.encode()).decode()})
            if rq.method=='PUT':
                b=json.loads(rq.post_data)
                if GAP and time.time()-s.last<GAP: s.last=time.time(); return await js({'message':'conflict'},409)
                if p in s.files and b.get('sha')!=s.files[p][1]: return await js({'message':'conflict'},409)
                if p not in s.files and b.get('sha'): return await js({'message':'bad'},422)
                text=base64.b64decode(b['content']).decode(); s.put(p,text); s.puts+=1; s.last=time.time()
                return await js({'content':{'sha':s.files[p][1]}},201)
        await js({'message':'nf'},404)
def day(mock):
    return {p:json.loads(v[0]) for p,v in mock.files.items() if p.startswith('data/log/')}
async def connect(pg,wait=True):
    await pg.click('.nav >> text=Asetukset')
    await pg.fill('#sy_o','me'); await pg.fill('#sy_t','ghp_test')
    await pg.click('text=Yhdistä ja testaa')
    if wait: await pg.wait_for_selector('text=Kaikki tallessa',timeout=60000)
    else: await pg.wait_for_timeout(1500)
async def log200(pg,g='200'):
    await pg.click('.nav >> text=Kirjaa'); await pg.click('#app button[data-act=logopen] >> nth=0')
    await pg.fill('#lgg',g); await pg.click('#sheet button.pri')
async def main():
    ok=True
    def check(name,cond,extra=''):
        nonlocal ok; ok&=bool(cond); print(('PASS ' if cond else 'FAIL ')+name,extra)
    async with async_playwright() as p:
        b=await p.chromium.launch(); mock=Mock()
        async def newdev():
            ctx=await b.new_context(viewport={'width':393,'height':852},locale='fi-FI'); pg=await ctx.new_page(); errs=[]
            pg.on('pageerror',lambda e:errs.append(str(e))); await ctx.route('https://api.github.com/**',mock.handler)
            await pg.goto(URL); return ctx,pg,errs
        ctxA,A,eA=await newdev()
        # public repo refusal
        mock.private=False; await connect(A,False)
        t=await A.inner_text('#sytxt'); check('public repo refused','julkinen' in t,t[:50])
        mock.private=True; await A.click('text=Yhdistä ja testaa'); await A.wait_for_selector('text=Kaikki tallessa',timeout=60000)
        check('connected: initial push', all(k in mock.files for k in ['data/foods.json','data/recipes.json','data/settings.json','data/weights.json']), list(mock.files))
        # make recipe + log on A
        await A.click('.nav >> text=Ruoat'); await A.click('text=+ Uusi ruoka'); await A.fill('#edn','Keitto')
        await A.fill('#edt','500 g naudan jauhelihaa 17 %\n2 dl kermaa'); await A.click('text=Tulkitse rivit'); await A.fill('#edc','700'); await A.click('#sheet button.pri')
        await log200(A); await A.evaluate('syncNow()'); await A.wait_for_timeout(500)
        d=day(mock); k=list(d)[0] if d else None
        check('recipe pushed', len(json.loads(mock.files['data/recipes.json'][0]))==1)
        check('log pushed', k and len(d[k])==1, k)
        ex=await A.evaluate('JSON.stringify(S)'); check('token not in exported state','ghp_test' not in ex)
        # device B
        ctxB,B,eB=await newdev(); await connect(B)
        await B.click('.nav >> text=Päivä'); txt=await B.inner_text('#app')
        check('device B pulled log', 'Keitto' in txt and '200 g' in txt, txt.replace('\n',' ')[:90])
        # offline on A
        await ctxA.set_offline(True); await log200(A,'100'); await A.evaluate('syncNow()'); await A.wait_for_timeout(300)
        st=await A.inner_text('#sy'); check('offline status', 'offline' in st, st)
        pre=len(day(mock)[k]); await ctxA.set_offline(False); await A.wait_for_timeout(6000)
        check('offline queue flushed', len(day(mock)[k])==pre+1, f'{pre}->{len(day(mock)[k])}')
        # concurrent edit: B adds entry & syncs, then A adds & syncs
        await log200(B,'50'); await B.evaluate('syncNow()'); await B.wait_for_timeout(500)
        await log200(A,'60'); await A.evaluate('syncNow()'); await A.wait_for_timeout(500)
        n=len(day(mock)[k]); na=await A.evaluate('S.log.length')
        check('concurrent merge keeps all entries', n==4 and na==4, f'remote {n}, A {na}')
        # 409 path: remote changes after A's tree fetch
        def ext():
            arr=json.loads(mock.files[k][0]); arr.append({'id':'ext1','ts':1,'date':k.split('/')[-1][:-5],'name':'Ulkoinen','g':10,'m':{'kcal':1,'p':0,'f':0,'c':0,'fi':0}}); mock.put(k,json.dumps(arr,indent=1))
        await log200(A,'30'); mock.hook=ext; await A.evaluate('syncNow()'); await A.wait_for_timeout(800)
        rem=day(mock)[k]; check('409 conflict resolved', len(rem)==6 and any(x['id']=='ext1' for x in rem), len(rem))
        # delete on A syncs
        await A.click('.nav >> text=Päivä'); await A.click('button[data-act=logdel] >> nth=0'); await A.evaluate('syncNow()'); await A.wait_for_timeout(500)
        check('delete synced', len(day(mock)[k])==5, len(day(mock)[k]))
        check('auth header used', mock.auth=={'Bearer ghp_test'}, mock.auth)
        print('errors',eA,eB)
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
