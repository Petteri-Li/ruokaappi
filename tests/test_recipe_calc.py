import os
import asyncio
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        ctx=await b.new_context(viewport={'width':393,'height':852},device_scale_factor=2,locale='fi-FI')
        pg=await ctx.new_page(); errs=[]
        pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto(os.environ.get('BASE_URL','http://localhost:8765/index.html'))
        await pg.click('text=Ruoat'); await pg.click('text=+ Uusi ruoka')
        await pg.fill('#edn','Jauhelihakeitto')
        await pg.fill('#edt','500 g naudan jauhelihaa 17 %\n2 dl kermaa\n100 g voita')
        await pg.click('text=Tulkitse rivit'); await pg.fill('#edc','800')
        await pg.screenshot(path='s_editor.png')
        await pg.click('text=Tallenna')
        await pg.click('.nav >> text=Kirjaa')
        await pg.screenshot(path='s_log.png')
        await pg.click('text=Kirjaa >> nth=1') if False else None
        await pg.click('#app button[data-act=logopen] >> nth=0')
        await pg.fill('#lgg','200')
        await pg.screenshot(path='s_sheet.png')
        await pg.click('#sheet button.pri')
        await pg.wait_for_timeout(200)
        await pg.screenshot(path='s_day.png')
        print(await pg.inner_text('#app'))
        await pg.click('.nav >> text=Asetukset'); await pg.screenshot(path='s_set.png',full_page=True)
        # reload persistence
        await pg.reload(); print('after reload:', (await pg.inner_text('#app'))[:120].replace('\n',' | '))
        print('errors',errs)
        await b.close()
asyncio.run(main())
