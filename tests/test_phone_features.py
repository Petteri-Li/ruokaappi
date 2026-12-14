import asyncio, json
from playwright.async_api import async_playwright
import os
URL=os.environ.get('BASE_URL','http://localhost:8765/index.html')
async def main():
    ok=True
    def check(n,c,x=''):
        nonlocal ok; ok&=bool(c); print(('PASS ' if c else 'FAIL ')+n,x)
    async with async_playwright() as p:
        b=await p.chromium.launch()
        ctx=await b.new_context(viewport={'width':393,'height':852},device_scale_factor=2,locale='fi-FI')
        pg=await ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto(URL)
        async def rows(t):
            return await pg.evaluate('''t=>qlParse(t).map(r=>[r.q,r.foodId?food(r.foodId).n:null,r.g,r.warn||''])''',t)
        r=await rows('1 kananmuna, 1 banaani ja kahvi kermalla'); print(r)
        names=[x[1] for x in r]
        check('example sentence',names==['Kananmuna','Banaani','Kahvi','Kerma 35 %'] and [x[2] for x in r]==[55,120,200,15],r)
        r=await rows('kahvi 1 dl kermaa'); check('kahvi 1 dl kermaa',[x[1] for x in r]==['Kahvi','Kerma 35 %'] and r[1][2]==100,r)
        r=await rows('2 paistettua kananmunaa voissa'); check('paistettu voissa',[x[1] for x in r]==['Kananmuna','Voi'] and r[0][2]==110 and r[1][2]==5,r)
        r=await rows('kaksi kananmunaa'); check('number word',r[0][2]==110,r)
        r=await rows('puoli avokadoa'); check('puoli avokadoa',r[0][1]=='Avokado' and r[0][2]==75,r)
        r=await rows('kananmuna 3 kpl'); check('trailing amount',r[0][2]==165,r)
        r=await rows('2 siivua edamia'); check('siivu',r[0][1]=='Edam-juusto' and r[0][2]==20,r)
        r=await rows('1 kuppi kahvia'); check('kuppi',r[0][1]=='Kahvi' and r[0][2]==200,r)
        # UI flow
        await pg.click('.nav >> text=Kirjaa'); await pg.fill('#qt','1 kananmuna, banaani ja kahvi kermalla'); await pg.click('[data-act=qlgo]')
        await pg.wait_for_selector('#qlrows .erow'); await pg.screenshot(path='s_ql.png')
        tot=await pg.inner_text('#qltot'); print(tot)
        await pg.click('[data-act=qladd][data-n=Voi]'); await pg.click('#sheet button.pri'); await pg.wait_for_timeout(300)
        n=await pg.evaluate('S.log.length'); kc=await pg.evaluate('Math.round(S.log.reduce((a,x)=>a+x.m.kcal,0))')
        check('quick log saved 5 entries',n==5,f'{n} entries {kc} kcal')
        # kpl chips
        await pg.click('.nav >> text=Kirjaa'); await pg.fill('#q','kananmuna'); await pg.click('#app button[data-act=logopen][data-k=f] >> nth=0')
        v=await pg.input_value('#lgg'); chips=await pg.inner_text('#sheet .chips'); check('default 1 kpl for egg',v=='55' and '2 kpl' in chips,f'{v} | {chips[:30]}')
        await pg.click('#sheet button[data-act=lgset]:has-text("2 kpl")'); check('2 kpl chip',await pg.input_value('#lgg')=='110')
        await pg.screenshot(path='s_chips.png'); await pg.click('#sheet button[data-act=close]')
        # migration from old state
        old=await pg.evaluate('''()=>{const st=JSON.parse(JSON.stringify(S));st.foods=st.foods.filter(f=>+f.id.slice(1)<59||!f.id.startsWith('s'));for(const f of st.foods){if(['Edam-juusto','Voi'].includes(f.n))delete f.u}st.meta.seedV=0;return st}''')
        await pg.evaluate('s=>localStorage.setItem("rpk_state_v1",s)',json.dumps(old)); await pg.reload()
        res=await pg.evaluate('''()=>({banana:!!S.foods.find(f=>f.n==='Banaani'),kahvi:!!S.foods.find(f=>f.n==='Kahvi'),edam:S.foods.find(f=>f.n==='Edam-juusto').u,seedV:S.meta.seedV,log:S.log.length,n:S.foods.length})''')
        check('migration adds new seeds, keeps log',res['banana'] and res['kahvi'] and res['edam']==10 and res['seedV']==2 and res['log']==5,res)
        # version in settings
        await pg.click('.nav >> text=Asetukset'); t=await pg.inner_text('#app'); check('version shown',bool(__import__('re').search(r'Versio \d',t)))
        print('errors',errs); await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
