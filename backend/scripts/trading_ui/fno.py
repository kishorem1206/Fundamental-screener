"""F&O before and after: every page, words and pixels. All F&O data calls are answered "no data", so nothing reaches Kite or NSE.

    cd backend && source scripts/bench_env.sh && .venv/bin/python scripts/trading_ui/fno.py [pages ...]
"""
import sys, asyncio, json, pathlib
sys.path[:0]=[str(pathlib.Path(__file__).parent),"."]
import run
from PIL import Image, ImageChops
from playwright.async_api import async_playwright
OUT=run.ROOT/"fno"; OUT.mkdir(parents=True,exist_ok=True)
P="overview screener stockdata technical chain oi volatility ivchart livecharts straddles strategy wizard expirytrades backtest market flows calendar study watchlist positions orders drafts brokers learn".split()
P=sys.argv[1:] or P
class T(run.Tape):
    async def play(self, route, log):
        r=route.request; u=r.url.split("/api/",1)[1]
        if u.startswith("auth/me"):
            x=await route.fetch(); a=await x.json(); a["role"]="admin"
            if isinstance(a.get("user"),dict): a["user"]["role"]="admin"
            return await route.fulfill(status=200,content_type="application/json",body=json.dumps(a))      # only this page's own answer; the account is unchanged
        k,_=run.key(r)
        if r.method=="GET" and not u.startswith(("fno","jobs")) and (run.REC/f"{k}.json").exists(): return await self.give(route,json.loads((run.REC/f"{k}.json").read_text()))
        await route.fulfill(status=503,content_type="application/json",body='{"detail":"No data in this test."}')
async def main():
    tok=run.session(); sem=asyncio.Semaphore(3); said={}
    try:
        async with async_playwright() as pw:
            b=await pw.chromium.launch()
            async def go(side,p,w,th):
                async with sem:
                    errs=[]; c,g=await run.page(b,side,w,th,tok,T(),[],errs,app_side="fno")
                    try:
                        await g.goto(f"http://localhost:{run.PORT[side]}/?section=fno&fno={p}&fno_symbol=NIFTY"); await run.settle(g); await g.mouse.move(5,2); await g.wait_for_timeout(200)
                        said[side,p,w,th]=(await g.locator("body").inner_text(), await g.locator(".fno").count(), errs)
                        await g.screenshot(path=str(OUT/f"{side}_{p}_{w}_{th}.png"))
                    except Exception as e: said[side,p,w,th]=("ERR "+str(e)[:150],0,errs)
                    await c.close()
            await asyncio.gather(*[go(s,p,w,t) for p in P for w,t in((1440,"light"),(1440,"dark"),(400,"light")) for s in("base","new")]); await b.close()
    finally: run.end_sessions()
    n=same=0
    for p in P:
        for w,t in((1440,"light"),(1440,"dark"),(400,"light")):
            n+=1; x,y=said["base",p,w,t],said["new",p,w,t]
            if x[0].startswith("ERR") or y[0].startswith("ERR"): print(p,w,t,x[0][:150],y[0][:150]); continue
            a,c=[Image.open(OUT/f"{s}_{p}_{w}_{t}.png").convert("RGB") for s in("base","new")]
            d=ImageChops.difference(a,c) if a.size==c.size else None; m=max(e[1] for e in d.getextrema()) if d else 999
            cnt=sum(d.convert("L").point(lambda v:255 if v else 0).histogram()[255:]) if d else -1
            if x[0]==y[0] and m<=3 and x[1]==y[1]==1 and x[2]==y[2]: same+=1
            else: print(p,w,t,"words",x[0]==y[0],"max",m,"pixels",cnt,d and d.getbbox(),"fno",x[1],y[1],x[2][:1],y[2][:1])
    print(same,"of",n,"the same")
asyncio.run(main())
