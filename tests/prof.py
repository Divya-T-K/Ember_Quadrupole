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
        b = await p.chromium.launch(**_launch_kwargs())
        for dsf in (1,2):
            pg = await b.new_page(viewport={'width':1600,'height':1000}, device_scale_factor=dsf)
            await pg.goto(GAME_URL); await pg.wait_for_timeout(300)
            r = await pg.evaluate('''(()=>{const Q=EmberQuadrupoleQA,g=Q.game;Q.startLevelNow(1);const l=g.levers[2];g.player.x=l.x;g.player.y=l.y;Q.interactLever(l);
               for(let k=0;k<600;k++){g.player.invuln=1;Q.advance(1/60);}
               const time=(fn)=>{fn();const t0=performance.now();for(let k=0;k<120;k++)fn();return +((performance.now()-t0)/120).toFixed(2)};
               const full=time(()=>Q.render());
               const upd=time(()=>{g.player.invuln=1;Q.advance(1/60)});
               let live=0; return {full, upd};})()''')
            print('dpr',dsf, r)
            await pg.close()
        await b.close()
asyncio.run(main())
