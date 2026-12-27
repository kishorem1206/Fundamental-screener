"""Every Trading view as an address and the clicks that open it. `new` replaces `do` where the redesigned page has another control."""
VIEWS = []


def v(id, url, do=(), new=None, **k):
    VIEWS.append({"id": id, "url": url, "do": list(do), "new": list(do if new is None else new), **k})


ROW = ("css", ".dl-main tbody tr")
O = "?section=opportunities"
GROUPS = ["Pre-breakout", "Momentum & strength", "Pullback & continuation", "Trend & structure", "Reversal & recovery", "Entry opportunities", "Elliott & Fibonacci", "Named setups"]
v("op", O)
v("op_rules", O, [("btn", "Rules")])
v("op_detail", O, [ROW])
v("op_all", O, [("btn", "Show all groups")])
for i, g in enumerate(GROUPS[1:], 1):
    v(f"op_g{i}", O, [("css", f"[role=group][aria-label='Setup group'] button:nth-child({i + 1})")], [("column",), ("css", f"[data-group-nav] [data-group]:nth-child({i + 1}) > button")])
v("op_explain", O, [("btn", "Explain")])
for t in ("rsi", "macd", "bollinger", "elliott"):
    v("te_" + t, f"?section=technical&tab={t}")
    v(f"te_{t}_d", f"?section=technical&tab={t}", [ROW] if t != "elliott" else [("css", ".dl-presets button:has-text('Watchlist')"), ROW])
v("te_elliott_watch", "?section=technical&tab=elliott", [("css", ".dl-presets button:has-text('Watchlist')")])
v("te_tv", "?section=technical&tab=tv")
C = "?section=technical&tab=chart&symbol=RELIANCE&tf=1D"
v("ch", C)
v("ch_summary", C, [], new=[("summary",)])      # the score, readings and key figures: beside the chart on a wide window, behind a button on a narrow one
for i in ("Financials", "Business", "Quality", "Technicals", "Seasonals", "News", "Filings", "Options", "Volatility", "Bonds", "ETFs", "Forecast", "Community"):
    v("cs_" + i.lower(), C, [("screen", i)])
PANELS = ("Watchlist", "Snapshot", "Details", "Plan a trade", "Hotlists", "Timeframes", "Sector and peers", "Patterns", "Elliott Wave", "Object tree", "Data window",
          "Alerts", "AI range", "Calendar", "News", "Notifications", "Strategy tester", "Help")
for i in PANELS:
    v("cp_" + i.lower().replace(" ", "_"), C, [("more", i)])
v("cm_types", C, [("css", "[aria-label='Chart type, intervals and settings']")])
v("cm_indicators", C, [("css", "[data-indicators-button]")])
v("cm_layouts", C, [("btn", "Layouts")])
v("cm_replay", C, [("btn", "Replay")])
v("cm_quick", C, [("btn", "Quick search")])
METHODS = ("qullamaggie", "minervini", "livermore", "zanger", "kell", "harris", "blueprint")
for m in METHODS:
    for w in ("today", "table", "guide"):
        v(f"su_{m}_{w}", f"?section=setups&setup={m}&setup_view={w}")
    v(f"su_{m}_x", f"?section=setups&setup={m}&setup_view=table", [ROW])
S = "?section=stages"
v("st", S)
for i, n in enumerate(("Stage 2 opportunities", "New Stage 2", "RS improving", "Transition watch", "Watchlist"), 1):
    v(f"st_p{i}", S, [("like", "^" + n)])
v("st_detail", S, [ROW]); v("st_guide", S, [("btn", "How to read this")]); v("st_thr", S, [("btn", "Thresholds")])
L = "?section=trendlines"
v("tl", L)
TL = ("Active setups", "Pre-Breakout", "Developing", "Breaking Out", "Confirmed", "Failed", "Early Formation", "All lines")
for i, n in enumerate(TL[1:], 1):
    v(f"tl_w{i}", L, [("btn", n)])
v("tl_day", L, [("btn", "Daily lines")])
for i, n in enumerate(TL[1:], 1):
    v(f"tl_d{i}", L, [("btn", "Daily lines"), ("btn", n)])
v("tl_detail", L, [ROW]); v("tl_guide", L, [("btn", "How to read this")]); v("tl_method", L, [("btn", "Method")]); v("tl_works", L, [("like", "^(See the results|Read the test)")])
D = "?section=daily"
v("da_movers", D)
for i in ("Losers", "Volume", "Turnover", "Delivery", "Turnover ↑ price up", "Turnover ↑ price down"):
    v("da_mv_" + i.lower().replace(" ", "_").replace("↑", "up"), D, [("btn", i)])
for i, t in (("unusual", "Unusual volume"), ("expansion", "Price & volume expansion"), ("highs", "Highs & lows"), ("closing", "Closing strength"), ("accumulation", "Accumulation"),
             ("delivery", "Delivery activity"), ("sectors", "Sector rotation"), ("research", "Research shortlist")):
    v("da_" + i, D, [("tab", t)])
v("da_glance", D, [("css", ".dl-main tbody tr td:nth-child(3)")])
M = "?section=market"
v("ms", M); v("ms_heat", M, [("btn", "Heatmap")]); v("ms_breadth", M, [("btn", "Basket and breadth analysis")]); v("ms_history", M, [("btn", "History")])
v("ms_guide", M, [("btn", "How to read this")]); v("ms_method", M, [("btn", "Method")]); v("ms_index", M, [ROW])
v("sh_ai", "?section=assistant")
A = "?section=assumptions"
LONG = "5e1e932a-65f3-44b0-8a32-9ba5255e7515"      # the bench user's longest chat
v("sh_ai_chat", f"?section=assistant&chat={LONG}")
v("sh_as1", A, new=[("like", "^Show all")]); v("sh_as1_change", A, [("css", "td[title='Click to override']")], [("css", ".as-cell")])
v("sh_as2", A, [("btn", "Ratios by industry")], [("tab", "Ratios by industry")]); v("sh_as2_open", A, [("btn", "Ratios by industry"), ("css", ".dl-main .dl-card button[aria-expanded]:not(.ai-mini)")], [("tab", "Ratios by industry"), ("btn", "Open all")])
v("sh_as3", A, [("btn", "Business models")], [("tab", "Business models")]); v("sh_as3_open", A, [("btn", "Business models")], [("tab", "Business models"), ("like", "^(Review|Details of)")])
v("sh_jobs", "?section=jobs"); v("sh_jobs_open", "?section=jobs", [("css", ".dl-main tr.pick:nth-child(3) button")])
# pages of the other sides: they must look exactly as before
for i in ("explore", "combined", "quick", "canslim", "macro", "portfolio"):
    v("other_" + i, f"?section={i}", side="investing")
