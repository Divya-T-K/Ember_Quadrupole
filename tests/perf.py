import os, pathlib
GAME_URL = (pathlib.Path(__file__).resolve().parent.parent / 'index.html').as_uri()
CHROME = os.environ.get('CHROME_PATH')  # optional: path to Chrome/Edge; default uses Playwright's Chromium
def _launch_kwargs(extra=None):
    kw = {'args': extra or []}
    if CHROME: kw['executable_path'] = CHROME
    return kw
import asyncio
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(**_launch_kwargs()); pg = await b.new_page(viewport={'width':1600,'height':1000}, device_scale_factor=2)
        errs=[]; pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type=='error' else None)
        await pg.goto(GAME_URL); await pg.wait_for_timeout(300)
        r = await pg.evaluate('''(()=>{const Q=EmberQuadrupoleQA,g=Q.game;Q.startLevelNow(1);const l=g.levers[2];g.player.x=l.x;g.player.y=l.y;Q.interactLever(l);
           for(let k=0;k<600;k++){g.player.invuln=1;Q.advance(1/60);} let t0=performance.now();
           for(let k=0;k<300;k++){g.player.invuln=1;Q.advance(1/60);Q.render();} const ms=(performance.now()-t0)/300;
           const live=g.state; return {msPerFrame:+ms.toFixed(2), live};})()''')
        print('L2 @ 3200x2000 backing store, update+render per frame:', r)
        for vw,vh in ((800,450),(1400,700),(600,900)):
            await pg.set_viewport_size({'width':vw,'height':vh}); await pg.wait_for_timeout(150)
            box = await pg.eval_on_selector('canvas','c=>{const r=c.getBoundingClientRect();return [Math.round(r.width),Math.round(r.height),c.width,c.height]}')
            print('viewport', (vw,vh), '-> css', box[:2], 'backing', box[2:], 'aspect', round(box[0]/box[1],3))
        print('errors', errs)
        await b.close()
asyncio.run(main())
