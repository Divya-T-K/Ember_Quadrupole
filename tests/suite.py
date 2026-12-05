import os, pathlib
GAME_URL = (pathlib.Path(__file__).resolve().parent.parent / 'index.html').as_uri()
CHROME = os.environ.get('CHROME_PATH')  # optional: path to Chrome/Edge; default uses Playwright's Chromium
def _launch_kwargs(extra=None):
    kw = {'args': extra or []}
    if CHROME: kw['executable_path'] = CHROME
    return kw
import asyncio, json
from playwright.async_api import async_playwright
URL=GAME_URL
results=[]
def check(name, cond, info=''):
    results.append((name, bool(cond), info)); print(('PASS ' if cond else 'FAIL ')+name+(' :: '+str(info) if info else ''))

# Autopilot (runs inside page). Switches each node just before each bend; player teleported to a safe dry lever.
AUTOPILOT = r"""
(args) => {
  const Q = window.EmberQuadrupoleQA, g = Q.game;
  const {level, frameDt, maxT, lead, mode} = args;
  Q.startLevelNow(level);
  const log = {switches:0, events:[]};
  const pickLever = (node) => { // highest dry lever of this node
    let best=null; for (const l of g.levers) if (l.node===node && !l.submerged && (!best || l.y < best.y)) best=l; return best; };
  let t=0;
  while (t < maxT && g.state === 'PLAYING') {
    for (let n=0;n<g.nodes.length;n++) {
      const node=g.nodes[n], ion=g.ions[n], tube=g.tubes[n];
      if (!node.available || ion.state==='delivered' || ion.state==='locked') continue;
      let want=null;
      if (ion.state==='waiting') want = node.cfg==='A' ? 'B' : 'A'; // any pull releases it
      else if (mode==='never') want=null;
      else {
        const nxt=tube.runs[ion.run+1];
        want = tube.runs[ion.run].required;
        if (nxt && nxt.startS - ion.s <= lead) want = nxt.required;
        if (lead < 0 && ion.run > 0 && ion.s - tube.runs[ion.run].startS < -lead) want = tube.runs[ion.run-1].required;
        if (mode==='wrong' && ion.state==='drifting') want = (want==='A'?'B':'A');
      }
      if (want && (ion.state==='waiting' || node.cfg!==want)) {
        const l=pickLever(n); if (!l) continue;
        if (l.cooldown>0) continue;
        g.player.x=l.x; g.player.y=l.y; g.player.vx=0; g.player.vy=0;
        Q.interactLever(l); log.switches++;
      }
    }
    // park the apprentice somewhere safe from drafts between pulls
    const safe = level===1 ? {x:860,y:200} : {x:64,y:300};
    g.player.x=safe.x; g.player.y=safe.y; g.player.vx=0; g.player.vy=0; g.player.invuln=0;
    if (g.exitOpen && g.exitAnim>0.7) { const e=g.def.exit; g.player.x=e.x+e.w/2; g.player.y=e.y+e.h; }
    Q.advance(frameDt); t+=frameDt;
  }
  return {state:g.state, t, deliveries:g.deliveries, stability:g.stability, stats:{...g.stats}, water:g.water.level,
          ions:g.ions.map(i=>({state:i.state,s:i.s,d:i.d,run:i.run})), exitOpen:g.exitOpen, lose:g.loseTitle, log};
}
"""

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(**_launch_kwargs(['--autoplay-policy=no-user-gesture-required']))
        pg = await b.new_page(viewport={'width':1200,'height':750})
        errs=[]
        pg.on('console', lambda m: errs.append(m.text) if m.type in ('error','warning') else None)
        pg.on('pageerror', lambda e: errs.append('PAGEERROR '+str(e)))
        await pg.goto(URL); await pg.wait_for_timeout(500)
        ev = pg.evaluate
        box = await pg.eval_on_selector('canvas','c=>{const r=c.getBoundingClientRect();return [r.left,r.top,r.width,r.height]}')
        sx = lambda x: box[0]+x*box[2]/960; sy = lambda y: box[1]+y*box[3]/600
        check('canvas scaled to window (16:10)', abs(box[2]/box[3]-1.6)<0.01, box)

        # 1. startup
        check('title state', await ev('EmberQuadrupoleQA.game.state')=='TITLE')
        await pg.mouse.click(sx(480), sy(464))  # LEVEL SELECT
        await pg.wait_for_timeout(800)
        check('level select via mouse', await ev('EmberQuadrupoleQA.game.state')=='LEVEL_SELECT')
        await pg.screenshot(path=str(pathlib.Path(__file__).resolve().parent.parent/'screenshots'/'select.png'))
        await pg.mouse.click(sx(670), sy(300))  # level 2 card
        await pg.wait_for_timeout(800)
        check('level 2 selectable', await ev('[EmberQuadrupoleQA.game.state, EmberQuadrupoleQA.game.def.id]')==['PLAYING',2])
        await pg.keyboard.press('Escape'); await pg.wait_for_timeout(100)
        check('Esc pauses', await ev('EmberQuadrupoleQA.game.state')=='PAUSED')
        await pg.mouse.click(sx(480), sy(381)) # pause: level select
        await pg.wait_for_timeout(800)
        await pg.mouse.click(sx(290), sy(300)) # level 1 card
        await pg.wait_for_timeout(800)
        check('level 1 selectable', await ev('[EmberQuadrupoleQA.game.state, EmberQuadrupoleQA.game.def.id]')==['PLAYING',1])
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=str(pathlib.Path(__file__).resolve().parent.parent/'screenshots'/'l1_start.png'))

        # 2. movement (real keys)
        x0 = await ev('EmberQuadrupoleQA.game.player.x')
        await pg.keyboard.down('d'); await pg.wait_for_timeout(250); await pg.keyboard.up('d')
        x1 = await ev('EmberQuadrupoleQA.game.player.x')
        check('D moves right', x1 > x0+15, (x0,x1))
        await pg.keyboard.down('ArrowLeft'); await pg.wait_for_timeout(250); await pg.keyboard.up('ArrowLeft')
        x2 = await ev('EmberQuadrupoleQA.game.player.x')
        check('ArrowLeft moves left', x2 < x1-15, (x1,x2))
        await pg.keyboard.down('a'); await pg.wait_for_timeout(900); await pg.keyboard.up('a')
        check('left wall stops player', abs(await ev('EmberQuadrupoleQA.game.player.x') - 34) < 0.01)
        await pg.keyboard.down('ArrowRight'); await pg.wait_for_timeout(1200); await pg.keyboard.up('ArrowRight')
        px = await ev('EmberQuadrupoleQA.game.player.x')
        check('solid step blocks walking (x stops at 150)', abs(px-150)<0.01, px)
        await pg.keyboard.press('w'); await pg.wait_for_timeout(120)
        check('W jumps', await ev('EmberQuadrupoleQA.game.player.y') < 540)
        await pg.wait_for_timeout(700)
        await pg.keyboard.down('ArrowUp'); await pg.keyboard.down('ArrowRight'); await pg.wait_for_timeout(260); await pg.keyboard.up('ArrowRight'); await pg.keyboard.up('ArrowUp')
        await pg.wait_for_timeout(600)
        pos = await ev('[EmberQuadrupoleQA.game.player.x, EmberQuadrupoleQA.game.player.y]')
        check('jumped onto the step (stands at y=520)', abs(pos[1]-520)<0.01, pos)
        # 4/3. interaction with E at lever L1 (x 210 on step)
        await ev('(()=>{const g=EmberQuadrupoleQA.game; g.player.x=210; g.player.y=520;})()')
        await pg.wait_for_timeout(60)
        await pg.keyboard.press('e'); await pg.wait_for_timeout(60)
        st = await ev('[EmberQuadrupoleQA.game.nodes[0].cfg, EmberQuadrupoleQA.game.ions[0].state]')
        check('E at lever switches to B and releases ion', st==['B','drifting'], st)
        # a second press inside the 0.35 s debounce window is ignored
        await pg.keyboard.press('e'); await pg.wait_for_timeout(30)
        check('debounce ignores an instant second press', await ev('EmberQuadrupoleQA.game.nodes[0].cfg')=='B')
        await pg.wait_for_timeout(400)
        # held E (auto-repeat) must not double-switch
        await pg.keyboard.down('e'); await pg.wait_for_timeout(600); await pg.keyboard.up('e')
        check('holding E switches only once', await ev('EmberQuadrupoleQA.game.nodes[0].cfg')=='A')
        await pg.wait_for_timeout(400)
        # mouse click on lever (in reach)
        await pg.mouse.click(sx(210), sy(500)); await pg.wait_for_timeout(60)
        check('mouse click on lever switches', await ev('EmberQuadrupoleQA.game.nodes[0].cfg')=='B')
        # click on far lever (U1) -> too far, no switch
        await pg.wait_for_timeout(400)
        await pg.mouse.click(sx(84), sy(285)); await pg.wait_for_timeout(60)
        check('clicking a lever out of reach does nothing', await ev('EmberQuadrupoleQA.game.nodes[0].cfg')=='B')
        await pg.screenshot(path=str(pathlib.Path(__file__).resolve().parent.parent/'screenshots'/'l1_drift.png'))
        check('no charcoal drafts in L1', await ev('EmberQuadrupoleQA.game.drafts.length')==0)
        tut = await ev('EmberQuadrupoleQA.game.tutorial.step')
        check('tutorial advancing', tut>=0, tut)

        # pause freezes clocks
        await pg.keyboard.press('p'); await pg.wait_for_timeout(50)
        t1 = await ev('EmberQuadrupoleQA.game.levelTime'); await pg.wait_for_timeout(600); t2 = await ev('EmberQuadrupoleQA.game.levelTime')
        check('pause freezes level clock', t1==t2 and await ev('EmberQuadrupoleQA.game.state')=='PAUSED')
        await pg.screenshot(path=str(pathlib.Path(__file__).resolve().parent.parent/'screenshots'/'paused.png'))
        await pg.keyboard.press('p'); await pg.wait_for_timeout(300)
        check('resume continues clock', await ev('EmberQuadrupoleQA.game.levelTime')>t2)
        # mute
        await pg.keyboard.press('m'); m1 = await ev('EmberQuadrupoleQA.audio.muted'); await pg.keyboard.press('m'); m2 = await ev('EmberQuadrupoleQA.audio.muted')
        check('M toggles mute', m1 is True and m2 is False)
        await pg.mouse.click(sx(756), sy(17)); check('mute button', await ev('EmberQuadrupoleQA.audio.muted') is True)
        await pg.mouse.click(sx(756), sy(17))
        check('audio context created after gesture', await ev('!!EmberQuadrupoleQA.audio.ctx'))

        # 8. restart via R resets everything
        await ev('(()=>{const g=EmberQuadrupoleQA.game; for(let i=0;i<1500;i++) EmberQuadrupoleQA.advance(1/60);})()')
        before = await ev('(()=>{const g=EmberQuadrupoleQA.game;return [g.levelTime,g.water.level,g.ions[0].s,g.nodes[0].cfg,g.state]})()')
        await pg.keyboard.press('r'); await pg.wait_for_timeout(30)
        after = await ev('''(()=>{const g=EmberQuadrupoleQA.game;const i=g.ions[0];return {lt:g.levelTime<0.2, w:g.water.level, next:g.water.nextRiseAt, s:i.s, d:i.d, vs:i.vs, vd:i.vd, st:i.state, cfg:g.nodes[0].cfg, stab:g.stability, del:g.deliveries, px:g.player.x, exit:g.exitOpen, subs:g.levers.filter(l=>l.submerged).length, state:g.state, tut:g.tutorial.step}})()''')
        check('restart resets ion, field, water, timers, player, levers', after=={'lt':True,'w':0,'next':10,'s':0,'d':0,'vs':0,'vd':0,'st':'waiting','cfg':'A','stab':100,'del':0,'px':64,'exit':False,'subs':0,'state':'PLAYING','tut':0}, (before, after))

        # 5. water timing (deterministic)
        w = await ev('''(()=>{const Q=EmberQuadrupoleQA,g=Q.game;Q.startLevelNow(0);const out=[];
           const at=(T)=>{while(g.levelTime<T-1e-9) Q.advance(1/60); return g.water.level;};
           out.push(at(9.95)); out.push(at(10.05)); out.push(at(19.95)); out.push(at(20.05));
           const sub20 = g.levers.map(l=>l.submerged);
           out.push(at(30.05)); const sub30=g.levers.map(l=>l.submerged);
           // submerged lever cannot be used
           const L1=g.levers[0]; const cfg=g.nodes[0].cfg; L1.cooldown=0; Q.interactLever(L1); const usedSub = g.nodes[0].cfg!==cfg;
           at(130); const max=g.water.level; const state=g.state; const upper=g.levers[2].submerged;
           return {out, sub20, sub30, usedSub, max, state, upper, nextRise:g.water.nextRiseAt};})()''')
        check('water 0% before 10s, 10% after', w['out'][0]==0 and abs(w['out'][1]-0.1)<1e-9, w['out'])
        check('water 20% after 20s', abs(w['out'][2]-0.1)<1e-9 and abs(w['out'][3]-0.2)<1e-9)
        check('lower lever L1 submerged at 30%, dry at 20%', w['sub20']==[False,False,False] and w['sub30']==[True,False,False], (w['sub20'],w['sub30']))
        check('submerged lever cannot switch', w['usedSub'] is False)
        check('water capped at 100%', w['max']==1, w['max'])
        check('upper lever stays usable at 100%', w['upper'] is False and w['state']=='PLAYING', w)

        # 4/6. L1 perfect autopilot (60 fps)
        r = await ev(AUTOPILOT, {'level':0,'frameDt':1/60,'maxT':200,'lead':8,'mode':'good'})
        check('L1 solvable by correct alternation -> WIN', r['state']=='WIN', r)
        check('L1 perfect run has no wall strikes', r['stats']['collisions']==0, r['stats'])
        await pg.wait_for_timeout(100); await pg.screenshot(path=str(pathlib.Path(__file__).resolve().parent.parent/'screenshots'/'l1_win.png'))
        # wrong config -> collisions, eventual loss
        r = await ev(AUTOPILOT, {'level':0,'frameDt':1/60,'maxT':200,'lead':8,'mode':'wrong'})
        check('incorrect config never succeeds, causes wall strikes and LOSE', r['state']=='LOSE' and r['deliveries']==0 and r['stats']['collisions']>0, r)
        await pg.wait_for_timeout(100); await pg.screenshot(path=str(pathlib.Path(__file__).resolve().parent.parent/'screenshots'/'l1_lose.png'))
        r = await ev(AUTOPILOT, {'level':0,'frameDt':1/60,'maxT':200,'lead':8,'mode':'never'})
        check('never switching: no false success', r['deliveries']==0 and r['state']=='LOSE', r)
        r = await ev(AUTOPILOT, {'level':0,'frameDt':1/60,'maxT':200,'lead':-30,'mode':'good'})
        check('L1 forgiving: switching ~0.8 s after each bend still wins', r['state']=='WIN' and r['stats']['collisions']==0, r['stats'])
        r = await ev(AUTOPILOT, {'level':0,'frameDt':1/60,'maxT':200,'lead':85,'mode':'good'})
        check('L1 early switch inside anticipation window is safe', r['state']=='WIN' and r['stats']['badSwitches']==0 and r['stats']['collisions']==0, r['stats'])
        r = await ev(AUTOPILOT, {'level':1,'frameDt':1/60,'maxT':300,'lead':-15,'mode':'good'})
        check('L2 slightly late switching still possible', r['state']=='WIN', r['stats'])
        r = await ev(AUTOPILOT, {'level':1,'frameDt':1/60,'maxT':300,'lead':6,'mode':'never'})
        check('L2 never switching cannot succeed', r['deliveries']==0 and r['state']=='LOSE', r['lose'])

        # frame-rate independence
        fr = await ev('''(()=>{const Q=EmberQuadrupoleQA,g=Q.game;const run=(dt)=>{Q.startLevelNow(0);g.player.x=84;g.player.y=300;Q.interactLever(g.levers[2]);
             while(g.levelTime<12-1e-9) Q.advance(dt); const i=g.ions[0]; return [i.s,i.d,g.levelTime];};
             return [run(1/30), run(1/60), run(1/144)];})()''')
        check('ion physics frame-rate independent (30/60/144 fps)', abs(fr[0][0]-fr[2][0])<1.0 and abs(fr[0][1]-fr[2][1])<0.5, fr)

        # stability bounded / velocity clamps
        cl = await ev('''(()=>{const Q=EmberQuadrupoleQA,g=Q.game;Q.startLevelNow(0);g.player.x=84;g.player.y=300;Q.interactLever(g.levers[2]);
            let maxvd=0,maxvs=0;for(let k=0;k<6000;k++){Q.advance(1/60);const i=g.ions[0];maxvd=Math.max(maxvd,Math.abs(i.vd));maxvs=Math.max(maxvs,i.vs);if(g.state!=='PLAYING')break;}
            return [maxvd,maxvs,g.stability>=0&&g.stability<=100];})()''')
        check('ion velocities clamped', cl[0]<=90 and cl[1]<=38*1.6+1e-6 and cl[2], cl)

        # stability rules: wrong switch -5, focus +10 capped
        sr = await ev('''(()=>{const Q=EmberQuadrupoleQA,g=Q.game;Q.startLevelNow(1);const l=g.levers[0];
            g.player.x=l.x;g.player.y=l.y;Q.interactLever(l); // release, cfg B (run 0 = H)
            for(let k=0;k<30;k++)Q.advance(1/60);
            l.cooldown=0; Q.interactLever(l); // B->A on H run, far from bend => wrong
            const a=g.stability; return [a, g.stats.badSwitches];})()''')
        check('wrong switch costs 5 stability', sr==[95,1], sr)

        # 7. Level 2 autopilot
        r = await ev(AUTOPILOT, {'level':1,'frameDt':1/60,'maxT':300,'lead':6,'mode':'good'})
        check('L2 solvable with both nodes -> WIN', r['state']=='WIN' and r['deliveries']==2, r)
        await pg.wait_for_timeout(100); await pg.screenshot(path=str(pathlib.Path(__file__).resolve().parent.parent/'screenshots'/'l2_win.png'))
        r2 = await ev(AUTOPILOT, {'level':1,'frameDt':1/144,'maxT':300,'lead':6,'mode':'good'})
        check('L2 also solvable at 144 fps', r2['state']=='WIN', r2['t'])
        # node independence + exit gating
        ng = await ev('''(()=>{const Q=EmberQuadrupoleQA,g=Q.game;Q.startLevelNow(1);
            const n2before=g.nodes[1].available; const lb=g.levers[4]; g.player.x=lb.x;g.player.y=lb.y;const c=g.nodes[1].cfg;Q.interactLever(lb);
            const dormantNoSwitch = g.nodes[1].cfg===c;
            // deliver ion 1 by autopilot-lite
            const l=g.levers[2]; g.player.x=l.x;g.player.y=l.y; Q.interactLever(l);
            let guard=0; while(g.ions[0].state!=='delivered' && guard++<20000){
              const ion=g.ions[0],tube=g.tubes[0];const nx=tube.runs[ion.run+1];let want=tube.runs[ion.run].required;if(nx&&nx.startS-ion.s<=6)want=nx.required;
              if(ion.state==='drifting'&&g.nodes[0].cfg!==want&&l.cooldown<=0){Q.interactLever(l);} g.player.x=64; g.player.y=300; g.player.invuln=0; Q.advance(1/60);}
            const after={n2:g.nodes[1].available, ion2:g.ions[1].state, exit:g.exitOpen, n1cfg:g.nodes[0].cfg, deliveries:g.deliveries};
            const n1=g.nodes[0].cfg; g.levers[4].cooldown=0; g.player.x=lb.x;g.player.y=lb.y; Q.interactLever(g.levers[4]);
            return {n2before, dormantNoSwitch, after, n1unchanged: g.nodes[0].cfg===n1, n2now:g.nodes[1].cfg, ion2now:g.ions[1].state};})()''')
        check('node 2 dormant until ion 1 delivered', ng['n2before'] is False and ng['dormantNoSwitch'] is True, ng)
        check('ion 1 delivery energizes node 2, exit still closed', ng['after']['n2'] is True and ng['after']['ion2']=='waiting' and ng['after']['exit'] is False, ng)
        check('nodes switch independently', ng['n1unchanged'] is True and ng['ion2now']=='drifting', ng)

        # drafts: deterministic + penalty
        dr = await ev('''(()=>{const Q=EmberQuadrupoleQA,g=Q.game;Q.startLevelNow(1);
            const pos=[];for(let k=0;k<3;k++){while(g.levelTime<5+k*0.5-1e-9)Q.advance(1/60);pos.push(g.drafts.map(d=>[+d.x.toFixed(2),+d.y.toFixed(2),d.active]));}
            Q.startLevelNow(1); const pos2=[];for(let k=0;k<3;k++){while(g.levelTime<5+k*0.5-1e-9)Q.advance(1/60);pos2.push(g.drafts.map(d=>[+d.x.toFixed(2),+d.y.toFixed(2),d.active]));}
            // move player into an active draft
            let hit=null; Q.startLevelNow(1); for(let k=0;k<3000;k++){Q.advance(1/60); const d=g.drafts[0]; if(d.active){g.player.x=d.x;g.player.y=d.y+20;g.player.vx=0;g.player.vy=0;Q.advance(1/60);hit=[g.stability,g.stats.draftHits,g.player.invuln>0];break;} else {g.player.x=64;g.player.y=560;}}
            const start = g.drafts.map(d=>d.active);
            return {same: JSON.stringify(pos)===JSON.stringify(pos2), moved: JSON.stringify(pos[0])!==JSON.stringify(pos[1]), hit};})()''')
        check('drafts deterministic and moving', dr['same'] and dr['moved'], dr)
        check('draft contact costs 20 stability (with i-frames)', dr['hit'] and dr['hit'][0]==80 and dr['hit'][1]==1 and dr['hit'][2], dr['hit'])
        ds = await ev('''(()=>{const Q=EmberQuadrupoleQA,g=Q.game;Q.startLevelNow(1);Q.advance(1/60);return g.drafts.map(d=>d.active||d.warn);})()''')
        check('drafts start dormant (fair start)', ds==[False,False,False], ds)

        # L2 water 15% + flood loss of node 1 controls
        fl = await ev('''(()=>{const Q=EmberQuadrupoleQA,g=Q.game;Q.startLevelNow(1);const lv=[];
            for(let T=10;T<=70;T+=10){while(g.levelTime<T+0.05-1e-9 && g.state==='PLAYING'){g.player.x=64;g.player.y=300;g.player.invuln=5;Q.advance(1/60);} lv.push(g.water.level);}
            return {lv, state:g.state, lose:g.loseTitle, t:g.levelTime, subs:g.levers.map(l=>l.submerged)};})()''')
        check('L2 water rises 15% per 10s', fl['lv'][:5]==[0.15,0.3,0.45,0.6,0.75], fl['lv'])
        check('node-1 levers all flooded -> clear LOSE (controls flooded)', fl['state']=='LOSE' and fl['lose']=='CONTROLS FLOODED' and 59.9<fl['t']<60.2, fl)
        check('upper lever B2 never submerged', fl['subs'][4] is False, fl['subs'])
        await pg.wait_for_timeout(100); await pg.screenshot(path=str(pathlib.Path(__file__).resolve().parent.parent/'screenshots'/'l2_flood.png'))

        # level transition: Continue from L1 win resets for L2
        await ev(AUTOPILOT, {'level':0,'frameDt':1/60,'maxT':200,'lead':8,'mode':'good'})
        await pg.wait_for_timeout(100)
        await pg.keyboard.press('Enter'); await pg.wait_for_timeout(900)
        tr = await ev('''(()=>{const g=EmberQuadrupoleQA.game;return {state:g.state,id:g.def.id,stab:g.stability,del:g.deliveries,w:g.water.level,lt:g.levelTime<1.5,ions:g.ions.map(i=>i.state),nodes:g.nodes.map(n=>[n.cfg,n.available])}})()''')
        check('Continue loads fresh Level 2', tr=={'state':'PLAYING','id':2,'stab':100,'del':0,'w':0,'lt':True,'ions':['waiting','locked'],'nodes':[['A',True],['A',False]]}, tr)
        await pg.wait_for_timeout(2500); await pg.screenshot(path=str(pathlib.Path(__file__).resolve().parent.parent/'screenshots'/'l2_play.png'))
        # mid-level L2 shot with drafts active
        await ev('''(()=>{const Q=EmberQuadrupoleQA,g=Q.game;const l=g.levers[2];g.player.x=l.x;g.player.y=l.y;Q.interactLever(l);for(let k=0;k<60*9;k++){const ion=g.ions[0],tube=g.tubes[0];const nx=tube.runs[ion.run+1];let want=tube.runs[ion.run].required;if(nx&&nx.startS-ion.s<=6)want=nx.required;if(ion.state==='drifting'&&g.nodes[0].cfg!==want&&l.cooldown<=0)Q.interactLever(l);g.player.x=150;g.player.y=400;g.player.invuln=0.01;Q.advance(1/60);}})()''')
        await pg.screenshot(path=str(pathlib.Path(__file__).resolve().parent.parent/'screenshots'/'l2_mid.png'))
        print('ERRORS:', errs)
        check('no console errors', len(errs)==0, errs)
        await b.close()
    print('\nSUMMARY: %d/%d passed' % (sum(1 for r in results if r[1]), len(results)))
asyncio.run(main())
