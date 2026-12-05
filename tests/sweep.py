import os, pathlib
GAME_URL = (pathlib.Path(__file__).resolve().parent.parent / 'index.html').as_uri()
CHROME = os.environ.get('CHROME_PATH')  # optional: path to Chrome/Edge; default uses Playwright's Chromium
def _launch_kwargs(extra=None):
    kw = {'args': extra or []}
    if CHROME: kw['executable_path'] = CHROME
    return kw
# How late can a player switch? Sweep lateness in px past each bend for both levels.
import asyncio
from playwright.async_api import async_playwright
exec(open(pathlib.Path(__file__).with_name('suite.py')).read().split('async def main')[0].split("AUTOPILOT = ")[0])
AP = open(pathlib.Path(__file__).with_name('suite.py')).read().split('AUTOPILOT = r"""')[1].split('"""')[0]
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(**_launch_kwargs()); pg = await b.new_page()
        await pg.goto(GAME_URL); await pg.wait_for_timeout(300)
        for lvl, lates in ((0,[0,30,50,70,90,110]),(1,[0,15,30,45,60])):
            for L in lates:
                r = await pg.evaluate(AP, {'level':lvl,'frameDt':1/60,'maxT':300,'lead':-L if L else 6,'mode':'good'})
                print('L%d late %3dpx (%.1fs): %s collisions=%d stab=%d' % (lvl+1, L, L/(38 if lvl==0 else 52), r['state'], r['stats']['collisions'], r['stability']))
        await b.close()
asyncio.run(main())
