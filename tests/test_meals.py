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
        ctx=await b.new_context(viewport={'width':393,'height':852},device_scale_factor=2,locale='fi-FI',timezone_id='Europe/Helsinki')
        await ctx.clock.set_fixed_time('2026-12-13T12:00:00+02:00')  # testit olettavat, että tänään on sunnuntai 13.12.2026
        pg=await ctx.new_page(); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto(URL)
        am=lambda d,t: pg.evaluate("([d,t])=>autoMeal(new Date(d+'T'+t+':00').getTime())",[d,t])
        wd=[('05:59','iltapala'),('06:00','aamiainen'),('10:59','aamiainen'),('11:00','lounas'),('13:59','lounas'),('14:00','snack'),('15:59','snack'),('16:00','paivallinen'),('19:59','paivallinen'),('20:00','iltapala'),('23:30','iltapala'),('00:30','iltapala')]
        bad=[(t,e,await am('2026-12-14',t)) for t,e in wd if await am('2026-12-14',t)!=e]; check('weekday meal boundaries (Mon)',not bad,bad)
        we=[('06:59','iltapala'),('07:00','snack'),('07:59','snack'),('08:00','aamiainen'),('11:59','aamiainen'),('12:00','lounas'),('15:59','lounas'),('16:00','snack'),('17:00','paivallinen'),('20:59','paivallinen'),('21:00','iltapala')]
        bad=[(t,e,await am('2026-12-12',t)) for t,e in we if await am('2026-12-12',t)!=e]; check('weekend meal boundaries (Sat)',not bad,bad)
        check('Sunday uses weekend, Friday weekday', await am('2026-12-13','08:30')=='aamiainen' and await am('2026-12-11','07:30')=='aamiainen' and await am('2026-12-13','07:30')=='snack')
        # day view groups (today is Sunday 13.12.)
        await pg.evaluate('''()=>{const d=todayStr();const mk=(id,t,name,fid,g,k,extra={})=>S.log.push({id,ts:new Date(d+'T'+t+':00').getTime(),date:d,rid:null,fid,name,g,m:{kcal:k,p:k*0.05,f:k*0.07,c:1,fi:0},...extra});
          mk('a1','09:00','Kananmuna','s11',55,79);mk('a2','13:00','Kinkku','s7',60,66);mk('a3','18:00','Lohi','s8',150,300);mk('a4','22:00','Mansikka','s50',100,30);mk('a5','16:30','Manteli','s40',30,180);
          mk('d1','09:10','Kahvi','s61',200,2);mk('d2','09:20','Kahvi','s61',200,2);
          save();render()}''')
        await pg.click('.nav >> text=Päivä')
        cards=await pg.evaluate("[...document.querySelectorAll('.meal')].map(c=>c.querySelector('b').textContent+'|'+c.querySelectorAll('[data-act=logedit]').length)")
        check('day grouped by meal',cards==['Aamiainen|3','Lounas|1','Päivällinen|1','Iltapala|1','Snäkit|1'],cards)
        await pg.screenshot(path='s_meals.png',full_page=True)
        # merge duplicates
        check('merge button only on breakfast', await pg.evaluate("[...document.querySelectorAll('[data-act=mergedup]')].length")==1)
        await pg.click('[data-act=mergedup]'); n=await pg.evaluate("S.log.filter(x=>x.name==='Kahvi').length"); g=await pg.evaluate("S.log.find(x=>x.name==='Kahvi').g")
        check('duplicates merged',n==1 and g==400,(n,g))
        await pg.click('#toast a'); n=await pg.evaluate("S.log.filter(x=>x.name==='Kahvi').length"); check('merge undo',n==2)
        await pg.click('[data-act=mergedup]')
        # edit grams
        await pg.click('#app [data-act=logedit]:has-text("Kananmuna")'); await pg.fill('#leg','110')
        prev=await pg.inner_text('#lep'); check('edit preview scaled',prev.startswith('158 kcal'),prev)
        await pg.click('#sheet [data-act=lesave]'); e=await pg.evaluate("S.log.find(x=>x.id==='a1')"); check('edit grams scales macros',e['g']==110 and round(e['m']['kcal'])==158,e)
        # time change on auto entry reassigns meal
        await pg.click('#app [data-act=logedit]:has-text("Kananmuna")'); await pg.fill('#let','14:00'); await pg.click('#sheet [data-act=lesave]')
        mo=await pg.evaluate("mealOf(S.log.find(x=>x.id==='a1'))"); check('time edit reassigns auto meal',mo=='lounas',mo)
        # manual meal override sticks
        await pg.click('#app [data-act=logedit]:has-text("Kananmuna")'); await pg.click('#sheet [data-act=lemeal][data-k=snack]'); await pg.click('#sheet [data-act=lesave]')
        e=await pg.evaluate("S.log.find(x=>x.id==='a1')"); check('manual meal override',e['meal']=='snack' and 'ma' not in e,e.get('meal'))
        await pg.click('#app [data-act=logedit]:has-text("Kananmuna")'); await pg.fill('#let','07:00'); await pg.click('#sheet [data-act=lesave]')
        check('manual meal kept after time edit',await pg.evaluate("mealOf(S.log.find(x=>x.id==='a1'))")=='snack')
        # edit delete + undo
        await pg.click('#app [data-act=logedit]:has-text("Mansikka")'); await pg.click('#sheet [data-act=ledel]'); check('delete from edit sheet',await pg.evaluate("!S.log.some(x=>x.id==='a4')"))
        await pg.click('#toast a'); check('undo delete',await pg.evaluate("S.log.some(x=>x.id==='a4')"))
        # + on Lounas -> kirjaa with preselected meal
        await pg.click('.meal:has(b:text("Lounas")) [data-act=addmeal]'); chip=await pg.inner_text('.chips button.on'); check('preselected meal chip',chip=='Lounas',chip)
        await pg.fill('#qt','banaani'); await pg.click('[data-act=qlgo]'); await pg.click('#sheet button.pri'); await pg.wait_for_timeout(200)
        e=await pg.evaluate("S.log.find(x=>x.name==='Banaani')"); check('logged to chosen meal (explicit)',e and e['meal']=='lounas' and 'ma' not in e,e and e.get('meal'))
        # auto-assigned meal for normal logging
        await pg.click('.nav >> text=Kirjaa'); await pg.fill('#qt','omena'); await pg.click('[data-act=qlgo]'); await pg.click('#sheet button.pri'); await pg.wait_for_timeout(200)
        e=await pg.evaluate("S.log.find(x=>x.name==='Omena')"); check('auto meal recorded (ma flag)',e and e.get('ma')==1 and e['meal'],e and (e.get('meal'),e.get('ma')))
        # single-food log sheet with meal chip change
        await pg.click('.nav >> text=Kirjaa'); await pg.fill('#q','kurkku'); await pg.click('#app button[data-act=logopen][data-k=f] >> nth=0'); await pg.click('#sheet [data-act=lgmeal][data-k=iltapala]'); await pg.click('#sheet button.pri'); await pg.wait_for_timeout(200)
        e=await pg.evaluate("S.log.find(x=>x.name==='Kurkku')"); check('log sheet meal override',e and e['meal']=='iltapala',e and e.get('meal'))
        # settings: change times
        await pg.click('.nav >> text=Asetukset')
        await pg.fill('input[data-in=mt][data-s=wd][data-k=aamiainen][data-i="1"]','10:00'); await pg.fill('input[data-in=mt][data-s=wd][data-k=lounas][data-i="0"]','10:00')
        check('meal time setting applied',await am('2026-12-14','10:30')=='lounas')
        check('settings file carries meals',await pg.evaluate("filesOf(S)['data/settings.json'].includes('\"meals\"')"))
        await pg.click('[data-act=mealreset]'); check('reset defaults',await am('2026-12-14','10:30')=='aamiainen')
        csvh=await pg.evaluate("csvText().split('\\n')[0]"); check('csv has ateria column',csvh.endswith('ateria'),csvh)
        await pg.screenshot(path='s_mealset.png',full_page=True)
        # legacy entry (no meal) still shows
        await pg.evaluate("S.log.push({id:'old1',ts:new Date(todayStr()+'T20:30:00').getTime(),date:todayStr(),name:'Vanha',g:10,m:{kcal:5,p:0,f:0,c:0,fi:0}});save()"); await pg.click('.nav >> text=Päivä')
        check('legacy entry shown under Päivällinen (Sunday 20:30)',await pg.evaluate("[...document.querySelectorAll('.meal')].some(c=>c.querySelector('b').textContent==='Päivällinen'&&c.textContent.includes('Vanha'))"))
        print('errors',errs); await b.close()
    print('ALL PASS' if ok else 'SOME FAILED')
asyncio.run(main())
