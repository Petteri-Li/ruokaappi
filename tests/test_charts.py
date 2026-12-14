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
        await pg.evaluate('''()=>{const rows=[[1,1900,20],[2,2000,24],[3,2300,40],[4,1800,40],[5,1900,10],[6,1700,12]];
          for(const [i,k,c] of rows){const d=new Date(Date.now()-i*864e5).toLocaleDateString('sv-SE');
            S.log.push({id:'t'+i,ts:Date.now()-i*864e5,date:d,rid:null,fid:null,name:'x',g:100,m:{kcal:k,p:k*0.025,f:k*0.07,c,fi:9}})}
          for(let i=7;i<=30;i++){const d=new Date(Date.now()-i*864e5).toLocaleDateString('sv-SE');if(i%3==0)continue;
            S.log.push({id:'u'+i,ts:Date.now()-i*864e5,date:d,rid:null,fid:null,name:'x',g:100,m:{kcal:1500+i*20,p:40+i,f:110,c:10+(i%4)*8,fi:8}})}
          save()}''')
        await pg.click('.nav >> text=Seuranta'); await pg.click('[data-act=range][data-n="7"]')
        cal=await pg.inner_text('.chart:has(.cal) .mute >> nth=0'); print(cal)
        check('calendar summary 4/6, best 2, current 2','4 / 6' in cal and 'pisin putki 2' in cal and 'nykyinen putki 2' in cal)
        classes=await pg.evaluate("[...document.querySelectorAll('.cd')].map(e=>e.className.split(' ')[1]||'')")
        check('calendar statuses oldest->newest',classes==['ok','ok','part','miss','ok','ok',''],classes)
        tips=await pg.evaluate("[...document.querySelectorAll('.chart svg rect[data-tip]')].map(e=>e.dataset.tip)")
        check('pct tip yesterday',any('Energia 95 %' in t for t in tips),[t for t in tips if 'Energia' in t][-1])
        await pg.screenshot(path='s_pct.png',full_page=True)
        # toggle series
        await pg.click('[data-act=ser][data-k=fi]'); tips=await pg.evaluate("[...document.querySelectorAll('.chart svg rect[data-tip]')].map(e=>e.dataset.tip)")
        check('series toggled off',not any('Kuitu' in t for t in tips))
        for k in ['k','p','f']: await pg.click(f'[data-act=ser][data-k={k}]')
        await pg.click('[data-act=ser][data-k=c]')  # last one cannot be removed
        on=await pg.evaluate('Object.values(UIP.ser).filter(Boolean).length'); check('last series stays on',on==1,on)
        await pg.click('[data-act=ser][data-k=k]')
        # stack
        await pg.click('[data-act=mode][data-k=stack]'); await pg.click('[data-act=range][data-n="30"]')
        n=await pg.evaluate("document.querySelectorAll('.chart svg rect[fill]:not([fill=transparent])').length")
        tips=await pg.evaluate("[...document.querySelectorAll('.chart svg rect[data-tip]')].map(e=>e.dataset.tip)")
        check('stack rendered',n>30 and any('rasva' in t for t in tips),n)
        await pg.screenshot(path='s_stack.png',full_page=True)
        # sep
        await pg.click('[data-act=mode][data-k=sep]'); cnt=await pg.evaluate("document.querySelectorAll('.chart svg').length"); check('separate: weight? 5 nutrition charts',cnt==5,cnt)
        # persistence
        await pg.reload(); await pg.click('.nav >> text=Seuranta'); m=await pg.evaluate('UIP.mode'); r=await pg.evaluate('UI.range'); check('mode and range persisted',m=='sep' and r==30,(m,r))
        await pg.click('[data-act=mode][data-k=pct]'); await pg.emulate_media(color_scheme='dark'); await pg.screenshot(path='s_pct_dark.png',full_page=True)
        print('errors',errs); await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
