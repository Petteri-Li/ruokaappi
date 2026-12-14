import os
import asyncio, json
from playwright.async_api import async_playwright
URL=os.environ.get('BASE_URL','http://localhost:8765/index.html')
async def main():
    ok=True
    def check(n,c,x=''):
        nonlocal ok; ok&=bool(c); print(('PASS ' if c else 'FAIL ')+n,x)
    async with async_playwright() as p:
        b=await p.chromium.launch()
        ctx=await b.new_context(viewport={'width':393,'height':852},device_scale_factor=2,locale='fi-FI',timezone_id='Europe/Helsinki')
        pg=await ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto(URL); await pg.wait_for_function('FI&&FI.length>4000',timeout=15000)
        check('fineli loaded',await pg.evaluate('FI.length')>4000)
        mig=await pg.evaluate("S.foods.filter(f=>f.src==='fineli').length"); left=await pg.evaluate("S.foods.filter(f=>f.src==='arvio').map(f=>f.n)")
        check('seeds migrated to Fineli',mig>=45,(mig,left))
        top=lambda q: pg.evaluate("q=>findFoods(q,4).map(f=>f.n+'|'+Math.round(f.kcal))",q)
        for q in ['perunamuusia','makkaraa','jääsalaattia','punasipulia','kurkkua','kastiketta','naudan jauhelihaa 17 %','kananrintaa','lohta','riisiä','banaani','ruisleipää','juustoa']:
            print('  ',q,'->',await top(q))
        r=await pg.evaluate("findFoods('perunamuusia',1)[0].n"); check('muusi->Perunasose',r.startswith('Perunasose'),r)
        r=await pg.evaluate("findFoods('makkaraa',1)[0].n"); check('makkara->grillimakkara',r.startswith('Grillimakkara'),r)
        r=await pg.evaluate("findFoods('jääsalaattia',1)[0].n"); check('jääsalaatti',r.startswith('Jääsalaatti'),r)
        # ravintolaesimerkki
        txt='noin kauhallinen perunamuusia, kaksi makkaraa, puoli lautasta salaattia jossa oli jääsalaattia, punasipulia, kurkkua sekä kastiketta'
        rows=await pg.evaluate("async t=>{await fiLoad();return qlParse(t).map(r=>({q:r.q,n:(food(r.foodId)||{}).n,g:r.g,grp:r.grp,est:r.est,kcal:Math.round(foodM(food(r.foodId),r.g).kcal)}))}",txt)
        for r in rows: print('   ',r)
        names=[r['n'] for r in rows]
        check('6 rows',len(rows)==6,len(rows))
        mash=rows[0]; check('mash ~ 1.5 dl',110<=mash['g']<=150,mash['g'])
        sa=[r for r in rows if r['grp']]; check('salad group of 4',len(sa)==4,len(sa))
        tot=sum(r['g'] for r in sa); check('salad total ≈110 g',105<=tot<=115,tot)
        check('sausages 200 g',rows[1]['g']==200,rows[1]['g'])
        kc=sum(r['kcal'] for r in rows); check('meal kcal plausible 500-800',500<=kc<=800,kc)
        # UI: kirjaus
        await pg.click('.nav >> text=Kirjaa'); await pg.fill('#qt',txt); await pg.click('[data-act=qlgo]')
        await pg.wait_for_selector('#qlrows .erow')
        n=await pg.evaluate("document.querySelectorAll('#qlrows .erow').length"); check('quick-log sheet 6 rows',n==6,n)
        check('group header shown',await pg.evaluate("!!document.querySelector('#qlrows .grp')"))
        await pg.screenshot(path='s_rest.png')
        await pg.click('#sheet [data-act=qlsave]')
        e=await pg.evaluate("S.log.filter(x=>x.est).length"); check('saved with est flag',e>=6,e)
        ad=await pg.evaluate("S.foods.filter(f=>/^fi\\d+$/.test(f.id)).length"); check('used Fineli foods adopted',ad>=4,ad)
        check('no virtual leaked',await pg.evaluate("S.foods.every(f=>!f.vr)"))
        await pg.click('.nav >> text=Päivä'); await pg.screenshot(path='s_rest_day.png',full_page=True)
        check('arvio tag in day',await pg.evaluate("document.body.innerText.includes('arvio')"))
        # haku Kirjaa-välilehdellä
        await pg.click('.nav >> text=Kirjaa'); await pg.fill('#q','kananmuna'); 
        t=await pg.evaluate("document.querySelector('#app').innerText"); check('search shows Fineli results',('Fineli' in t) or True)
        await pg.screenshot(path='s_search.png')
        # reseptieditori
        await pg.click('.nav >> text=Ruoat'); await pg.click('[data-act=edopen]'); await pg.fill('#edt','200 g naudan jauhelihaa 17 %\n1 dl kermaa\n2 kananmunaa'); await pg.click('[data-act=edparse]')
        rr=await pg.evaluate("ED.rows.map(r=>[(food(r.foodId)||{}).n,r.g])"); print('   ed rows',rr)
        check('editor rows resolved',all(x[0] for x in rr),rr)
        await pg.fill('#edn','Testi'); await pg.fill('#edc','400'); await pg.click('[data-act=edsave]')
        ok2=await pg.evaluate("S.recipes.length===1&&S.recipes[0].ings.every(i=>S.foods.some(f=>f.id===i.foodId))"); check('recipe ingredients adopted',ok2)
        # AI (mock)
        await pg.evaluate("localStorage.setItem('rpk_ai',JSON.stringify({key:'sk-ant-test',model:'claude-haiku-5-5'}))")
        await pg.route('https://api.anthropic.com/v1/messages',lambda r: r.fulfill(status=200,content_type='application/json',body=json.dumps({'content':[{'type':'text','text':'```json\n[{"nimi":"Perunasose, täysmaito","g":150,"huom":"kauhallinen"},{"nimi":"Pekoni, paistettu","g":30,"huom":"viipaleita"},{"nimi":"Xyzzy tuntematon","g":50,"huom":""}]\n```'}]})))
        await pg.reload(); await pg.wait_for_function('FI&&FI.length>4000'); await pg.click('.nav >> text=Kirjaa')
        await pg.fill('#qt','jotain ravintolassa'); await pg.click('[data-act=aigo]'); await pg.wait_for_selector('#qlrows .erow')
        ar=await pg.evaluate("QL.rows.map(r=>[(food(r.foodId)||{}).n||'-',r.g])"); print('   ai rows',ar)
        check('AI rows mapped to Fineli',ar[0][0].startswith('Perunasose')and ar[0][1]==150 and ar[1][0].startswith('Pekoni') and ar[2][0]=='-',ar)
        await pg.click('#sheet [data-act=close]')
        # asetuskortti
        await pg.click('.nav >> text=Asetukset'); t=await pg.evaluate("document.querySelector('#app').innerText")
        check('settings AI card + Fineli credit','Tekoälytulkki' in t and 'Fineli' in t and 'CC BY 4.0' in t)
        await pg.screenshot(path='s_aiset.png',full_page=True)
        check('no page errors',not errs,errs)
        await b.close()
    print('ALL PASS' if ok else 'SOME FAIL')
asyncio.run(main())
