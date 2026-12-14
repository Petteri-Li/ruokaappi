import asyncio, json, base64
from playwright.async_api import async_playwright
import os
URL=os.environ.get('BASE_URL','http://localhost:8765/index.html')
CORS={'access-control-allow-origin':'*'}
import barcode
CODE=barcode.get('ean13','641140210002').get_fullcode()
PRODUCTS=[
 {'code':CODE,'product_name':'Parempi Nauta jauheliha 17 %','brands':'Atria','quantity':'400 g','product_quantity':'400','nutriments':{'energy-kcal_100g':231,'proteins_100g':17,'fat_100g':18,'carbohydrates_100g':0.5,'fiber_100g':0}},
 {'code':'6410000000012','product_name':'Atria Jauheliha tuntematon','brands':'Atria','quantity':'500 g','nutriments':{'proteins_100g':10}},
]
async def off(route):
    u=route.request.url
    if 'search.pl' in u:
        assert 'finland' in u, u
        return await route.fulfill(status=200,headers={**CORS,'content-type':'application/json'},body=json.dumps({'products':PRODUCTS}))
    if '/api/v2/product/' in u:
        c=u.split('/product/')[1].split('.json')[0]
        pr=[x for x in PRODUCTS if x['code']==c]
        return await route.fulfill(status=200,headers={**CORS,'content-type':'application/json'},body=json.dumps({'status':1,'product':pr[0]} if pr else {'status':0}))
    await route.fulfill(status=404,body='')
async def main():
    ok=True
    def check(n,c,x=''):
        nonlocal ok; ok&=bool(c); print(('PASS ' if c else 'FAIL ')+n,x)
    async with async_playwright() as p:
        b=await p.chromium.launch()
        ctx=await b.new_context(viewport={'width':393,'height':852},device_scale_factor=2,locale='fi-FI')
        await ctx.route('https://world.openfoodfacts.org/**',off)
        pg=await ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto(URL)
        # ZXing decode
        data='data:image/png;base64,'+base64.b64encode(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'ean.png'),'rb').read()).decode()
        await pg.evaluate('loadZX()')
        txt=await pg.evaluate('''async(d)=>{const r=new ZXing.BrowserMultiFormatReader();const x=await r.decodeFromImageUrl(d);return x.getText()}''',data)
        check('ZXing decodes EAN-13',txt==CODE,f'{txt} vs {CODE}')
        # parser pkt
        r=await pg.evaluate('''()=>{const a=makeRow("1 paketti Atrian parempi nauta jauheliha"),b=makeRow("paketillinen Atrian jauhelihaa");return [a.unit,a.amt,a.warn,b.unit,b.amt]}''')
        check('pkt parsing',r[0]=='pkt' and r[1]==1 and r[3]=='pkt',r)
        # recipe editor flow with OFF row search
        await pg.click('.nav >> text=Ruoat'); await pg.click('text=+ Uusi ruoka'); await pg.fill('#edn','Testipihvi')
        await pg.fill('#edt','1 paketti Atrian parempi nauta jauheliha'); await pg.click('text=Tulkitse rivit')
        await pg.click('button[data-act=offrow]'); await pg.wait_for_selector('#offres .item')
        items=await pg.inner_text('#offres'); check('OFF results shown','Atria Parempi Nauta' in items and 'puutteelliset' in items)
        await pg.click('#offres button[data-act=offadd]')
        g=await pg.input_value('input[data-in=edg]'); fid=await pg.evaluate("ED.rows[0].foodId")
        check('row uses OFF food with pack weight',g=='400' and (await pg.evaluate(f"food('{fid}').bc"))==CODE,g)
        await pg.fill('#edc','350'); await pg.click('#sheet button.pri')
        check('recipe saved', await pg.evaluate('S.recipes.length')==1)
        # barcode typed in Kirjaa -> local food found -> log sheet
        await pg.click('.nav >> text=Kirjaa'); await pg.click('button[data-act=offlog]')
        await pg.fill('#off_bc',CODE); await pg.click('button[data-act=offbc]'); await pg.wait_for_selector('#lgg')
        check('barcode -> local food -> log sheet', True)
        await pg.fill('#lgg','150'); await pg.click('#sheet button.pri'); await pg.wait_for_timeout(200)
        # unknown barcode
        await pg.click('.nav >> text=Kirjaa'); await pg.click('button[data-act=offlog]'); await pg.fill('#off_bc','12345670'); await pg.click('button[data-act=offbc]')
        await pg.wait_for_selector('button[data-act=offmanual]'); check('unknown barcode offers manual add',True)
        await pg.click('button[data-act=offback]')
        # seed data across days for charts
        await pg.evaluate('''()=>{const t=new Date();
          for(let i=1;i<=40;i++){const d=new Date(t.getTime()-i*864e5).toLocaleDateString('sv-SE');
            if(i%5===0)continue;
            const k=1500+((i*137)%900);S.log.push({id:'t'+i,ts:Date.now()-i*864e5,date:d,rid:null,fid:null,name:'x',g:100,m:{kcal:k,p:k*0.025,f:k*0.075,c:12+(i%9)*2,fi:8}});
            if(i%2===0)S.weights.push({id:'w'+i,date:d,kg:84-(40-i)*0.06+((i*7)%5)*0.15,ts:i,ut:i})}
          save()}''')
        await pg.click('.nav >> text=Seuranta'); await pg.click('[data-act=mode][data-k=sep]'); await pg.wait_for_timeout(200)
        n=await pg.evaluate("document.querySelectorAll('.chart svg').length"); check('charts rendered (1 weight + 5 nutrition)',n==6,n)
        await pg.screenshot(path='s_track1.png',full_page=True)
        await pg.click('[data-act=range][data-n="90"]'); await pg.click('[data-act=range][data-n="7"]'); await pg.click('.chart rect[data-tip] >> nth=3')
        print('tip:',(await pg.inner_text('.chart:nth-of-type(2) .tip'))[:60] if False else '')
        # dark mode screenshot
        await pg.emulate_media(color_scheme='dark'); await pg.click('[data-act=range][data-n="30"]'); await pg.screenshot(path='s_track_dark.png',full_page=True)
        # weight save
        await pg.fill('#wkg','81,9'); await pg.click('[data-act=wsave]'); await pg.wait_for_timeout(200)
        check('weight saved', await pg.evaluate("S.weights.some(w=>w.kg===81.9)"))
        print('errors',errs)
        await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
