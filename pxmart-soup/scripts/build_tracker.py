#!/usr/bin/env python3
"""Build the 全聯 sales tracking sheet (HTML with inline SVG) from daily.json.

Usage: build_tracker.py <daily.json> <out.html> [delivered=26000] [channels.json]
channels.json (optional) holds other-channel sales (團購、MOMO) that ship from the same stock.
Render afterwards with reports/render-pdf.js; the page needs reports/report.css beside it.
"""
import sys, json, datetime as dt, html

TAX = 1.05
COSTS = {"花膠": 73.5, "干貝": 68.25}
PRODUCED = {"花膠": 13200, "干貝": 13200}
FIXED = 50000 + 37800 + 107520 + (14250 + 40000) * TAX
DM_START, DM_END, DM_PRICE = "2026-11-20", "2026-12-17", 169
CLOSE = "2027-03-15"           # 整案結算日（損益兩平目標日）
SEASON_END = "2027-03-15"      # 推估到結算日
GOLD, INK, GREY, LIGHT, MUTED = "#C9A227", "#111111", "#9A9A9A", "#E4E4E4", "#5A5A5A"
GROUPS = ["週一二", "週三至五", "週六日"]
LINE = ["#8C8C8C", "#111111", "#C9A227"]
FF = "'IBM Plex Sans','Noto Sans CJK TC',sans-serif"

def key(name): return "花膠" if "花膠" in name else "干貝"
def D(s): return dt.date.fromisoformat(s)
def fmt(n): return f"{round(n):,}"

def main(src, out, delivered=26000, ch_path=None):
    doc = json.load(open(src, encoding="utf-8"))
    ch = {"花膠": 0, "干貝": 0}; ch_rev = 0.0
    if ch_path:
        for r in json.load(open(ch_path, encoding="utf-8")).get("rows", []):
            if r.get("qty"):
                ch[key(r.get("sku", ""))] += int(r["qty"]); ch_rev += int(r["qty"]) * float(r.get("net") or 0)
    ch_total = ch["花膠"] + ch["干貝"]
    stock_px = delivered - ch_total          # 全聯可賣（扣掉團購等已出貨）
    by = {}
    pw = pq = 0
    for r in doc["rows"]:
        d = by.setdefault(r["d"], {"花膠": 0, "干貝": 0})
        d[key(r["sku"])] += r["qty"]
        if r.get("price"): pw += r["price"] * r["qty"]; pq += r["qty"]
    first = min(by); last = max(by)
    days = []
    d = D(first)
    while d <= D(last):
        v = by.get(d.isoformat(), {"花膠": 0, "干貝": 0})
        days.append({"d": d.isoformat(), "a": v["花膠"], "b": v["干貝"], "t": v["花膠"] + v["干貝"]})
        d += dt.timedelta(days=1)
    launch = next(x["d"] for x in days if x["t"] >= 20)
    cum = 0
    for x in days:
        cum += x["t"]; x["cum"] = cum
    for i, x in enumerate(days):
        w = days[max(0, i - 6):i + 1]
        x["ma"] = sum(y["t"] for y in w) / len(w) if x["d"] >= launch else None
    total = cum; ta = sum(x["a"] for x in days); tb = sum(x["b"] for x in days)

    # break-even at the actual weighted price, V7 rates, no reverse logistics
    P = pw / pq if pq else 175
    pin = P * 0.7682; fee = P * 0.045 * TAX + pin * 0.10 * TAX
    prod_cost = sum(PRODUCED[k] * COSTS[k] for k in COSTS)
    # 全聯 packs still needed to break even once the group-buy receipts are counted
    be = (prod_cost + delivered * 3.15 + FIXED - ch_rev) / (pin - fee)
    last7 = days[-7:]
    # three day groups: 0 = 週一二, 1 = 週三至五, 2 = 週六日
    G = lambda d: 0 if d.weekday() <= 1 else (1 if d.weekday() <= 4 else 2)
    g_avg = []
    for g in range(3):
        xs = [x["t"] for x in last7 if G(D(x["d"])) == g]
        g_avg.append(sum(xs) / len(xs) if xs else 0)
    avg7 = sum(x["t"] for x in last7) / 7
    left_close = (D(CLOSE) - D(last)).days
    need_be = max(0, (be - total) / left_close) if left_close > 0 else 0
    need_all = max(0, (stock_px - total) / left_close) if left_close > 0 else 0
    def project(to):
        n = total; d = D(last) + dt.timedelta(days=1)
        while d <= D(to):
            n += g_avg[G(d)]
            d += dt.timedelta(days=1)
        return n
    p_close, p_end = project(CLOSE), project(SEASON_END)
    n_, d_ = total, D(last); sold_out_all = None
    while sold_out_all is None and d_ < D(CLOSE) + dt.timedelta(days=365):
        d_ += dt.timedelta(days=1); n_ += g_avg[G(d_)]
        if n_ >= stock_px: sold_out_all = d_
    all_sold = total + ch_total
    # ---------- per SKU: pace, sell-out date, gap at close ----------
    per_stock = delivered / 2
    sku_info = []
    for k, nm in (("a", "花膠（御膳花膠金湯燉雞）"), ("b", "雞白湯（雞白湯鍋底）")):
        stock_k = per_stock - ch["花膠" if k == "a" else "干貝"]
        cum_k = sum(x[k] for x in days)
        ga = []
        for g in range(3):
            xs = [x[k] for x in last7 if G(D(x["d"])) == g]
            ga.append(sum(xs) / len(xs) if xs else 0)
        n_, d_ = cum_k, D(last); sold_out = None; path = [(D(last), cum_k)]
        while d_ < D(CLOSE) or (sold_out is None and d_ < D(CLOSE) + dt.timedelta(days=200)):
            d_ += dt.timedelta(days=1); n_ += ga[G(d_)]
            if d_ <= D(CLOSE): path.append((d_, min(n_, stock_k)))
            if sold_out is None and n_ >= stock_k: sold_out = d_
        at_close = cum_k + sum(ga[G(D(last) + dt.timedelta(days=i))] for i in range(1, (D(CLOSE) - D(last)).days + 1))
        sku_info.append({"k": k, "name": nm, "cum": cum_k, "stock": stock_k, "ch": per_stock - stock_k, "g": ga, "avg": sum(x[k] for x in last7) / 7, "out": sold_out,
                         "at_close": at_close, "path": path, "series": [(D(x["d"]), 0) for x in days]})
        c = 0
        sku_info[-1]["series"] = []
        for x in days:
            c += x[k]; sku_info[-1]["series"].append((D(x["d"]), c))
    # overall = sum of each product's own projection, each capped at its own stock
    p_close = sum(min(si["at_close"], si["stock"]) for si in sku_info)
    outs = [si["out"] for si in sku_info]
    sold_out_all = max(outs) if all(outs) else None
    proj_total = {}
    for si in sku_info:
        for d, v in si["path"]:
            proj_total[d] = proj_total.get(d, 0) + v
    p_end = proj_total.get(D(SEASON_END), p_close)
    on_track = avg7 >= need_be

    # weekly table from launch
    weeks = []
    ws = D(launch) - dt.timedelta(days=D(launch).weekday())   # Monday of launch week
    while ws <= D(last):
        we_ = min(ws + dt.timedelta(days=6), D(last))
        xs = [x for x in days if max(ws.isoformat(), launch) <= x["d"] <= we_.isoformat()]
        ga = []
        for g in range(3):
            gx = [x["t"] for x in xs if G(D(x["d"])) == g]
            ga.append(sum(gx) / len(gx) if gx else None)
        weeks.append({"s": max(ws, D(launch)), "mon": ws, "e": we_, "a": sum(x["a"] for x in xs), "b": sum(x["b"] for x in xs),
                      "t": sum(x["t"] for x in xs), "n": len(xs), "cum": xs[-1]["cum"], "g": ga})
        ws += dt.timedelta(days=7)

    # ---------- chart 1: daily bars + 7-day average, DM band ----------
    W, H, L, R, T, B = 920, 300, 44, 20, 26, 40
    pw_, ph = W - L - R, H - T - B; base = T + ph
    xs_days = [x for x in days if x["d"] >= "2026-10-15"]
    n = len(xs_days)
    ymax = max(400, (max(x["t"] for x in xs_days) // 100 + 1) * 100)
    X = lambda i: L + (i + 0.5) / n * pw_
    Y = lambda v: base - v / ymax * ph
    bw = pw_ / n * 0.72
    s = [f'<svg viewBox="0 0 {W} {H}" font-family="{FF}">']
    idx = {x["d"]: i for i, x in enumerate(xs_days)}
    a = idx.get(DM_START); b = idx.get(min(DM_END, xs_days[-1]["d"]))
    if a is not None:
        s.append(f'<rect x="{X(a) - pw_ / n / 2:.1f}" y="{T}" width="{(b - a + 1) * pw_ / n:.1f}" height="{ph}" fill="#F6EFD9"/>')
        s.append(f'<text x="{X(a) - pw_ / n / 2 + 6:.1f}" y="{T + 14}" font-size="11" fill="{MUTED}">火鍋祭 DM ${DM_PRICE}（{DM_START[5:].replace("-", "/")}–{DM_END[5:].replace("-", "/")}）</text>')
    for v in range(100, ymax + 1, 100):
        s.append(f'<line x1="{L}" x2="{L + pw_}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{LIGHT}" stroke-width="0.6"/>'
                 f'<text x="{L - 6}" y="{Y(v) + 4:.1f}" text-anchor="end" font-size="10.5" fill="{MUTED}">{v}</text>')
    BAR = ["#DDDDDD", "#C4C4C4", "#E9DCAE"]
    for i, x in enumerate(xs_days):
        s.append(f'<rect x="{X(i) - bw / 2:.1f}" y="{Y(x["t"]):.1f}" width="{bw:.1f}" height="{base - Y(x["t"]):.1f}" fill="{BAR[G(D(x["d"]))]}"/>')
    # one horizontal segment per block (週一二／週三至五／週六日) at that block's average
    blocks, cur = [], None
    for i, x in enumerate(xs_days):
        if x["d"] < launch: continue
        dd = D(x["d"]); key_ = (dd - dt.timedelta(days=dd.weekday()), G(dd))
        if not cur or cur["k"] != key_:
            cur = {"k": key_, "g": G(dd), "i0": i, "i1": i, "v": []}; blocks.append(cur)
        cur["i1"] = i; cur["v"].append(x["t"])
    for bl in blocks:
        v = sum(bl["v"]) / len(bl["v"])
        x_a, x_b = X(bl["i0"]) - pw_ / n / 2 + 1, X(bl["i1"]) + pw_ / n / 2 - 1
        s.append(f'<line x1="{x_a:.1f}" x2="{x_b:.1f}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{LINE[bl["g"]]}" stroke-width="2.6" stroke-linecap="round"/>')
    for bl in blocks[-3:]:
        v = sum(bl["v"]) / len(bl["v"])
        s.append(f'<text x="{(X(bl["i0"]) + X(bl["i1"])) / 2:.1f}" y="{Y(v) - 6:.1f}" text-anchor="middle" font-size="11.5" font-weight="700" fill="{INK}">{round(v)}</text>')
    s.append(f'<line x1="{L}" x2="{L + pw_}" y1="{Y(need_be):.1f}" y2="{Y(need_be):.1f}" stroke="{INK}" stroke-width="1" stroke-dasharray="5 4"/>')
    s.append(f'<text x="{L + 4}" y="{Y(need_be) - 5:.1f}" font-size="11" fill="{INK}">損益兩平所需 {round(need_be)}／日</text>')
    for i, x in enumerate(xs_days):
        dd = D(x["d"])
        if dd.weekday() == 0 or x["d"] == launch:
            s.append(f'<text x="{X(i):.1f}" y="{base + 16}" text-anchor="middle" font-size="10.5" fill="{INK}">{dd.month}/{dd.day}</text>')
    s.append(f'<line x1="{L}" x2="{L + pw_}" y1="{base}" y2="{base}" stroke="{INK}" stroke-width="0.8"/>')
    for j, lab in enumerate(GROUPS):
        x_ = L + pw_ - 330 + j * 110
        s.append(f'<rect x="{x_}" y="{T - 21}" width="10" height="10" fill="{BAR[j]}"/><line x1="{x_ + 14}" x2="{x_ + 34}" y1="{T - 16}" y2="{T - 16}" stroke="{LINE[j]}" stroke-width="2.6"/>'
                 f'<text x="{x_ + 39}" y="{T - 11}" font-size="11" fill="{INK}">{lab}</text>')
    s.append("</svg>")
    chart1 = "".join(s)

    # ---------- chart 2: cumulative vs break-even path and stock ----------
    W, H, L, R, T, B = 920, 290, 56, 150, 20, 40
    pw_, ph = W - L - R, H - T - B; base = T + ph
    x0, x1 = D(launch) - dt.timedelta(days=2), D(SEASON_END)
    span = (x1 - x0).days
    X = lambda d: L + (d - x0).days / span * pw_
    ymax = (delivered // 5000 + 1) * 5000
    Y = lambda v: base - v / ymax * ph
    s = [f'<svg viewBox="0 0 {W} {H}" font-family="{FF}">']
    for v in range(5000, ymax + 1, 5000):
        s.append(f'<line x1="{L}" x2="{L + pw_}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{LIGHT}" stroke-width="0.6"/>'
                 f'<text x="{L - 6}" y="{Y(v) + 4:.1f}" text-anchor="end" font-size="10.5" fill="{MUTED}">{v:,}</text>')
    s.append(f'<line x1="{L}" x2="{L + pw_}" y1="{Y(stock_px):.1f}" y2="{Y(stock_px):.1f}" stroke="{INK}" stroke-width="0.8"/>'
             f'<text x="{L + pw_ + 6}" y="{Y(stock_px) - 4:.1f}" font-size="11" fill="{INK}">全聯可賣 {stock_px:,}</text>'
             + (f'<text x="{L + pw_ + 6}" y="{Y(stock_px) + 10:.1f}" font-size="10" fill="{MUTED}">交貨 {delivered:,}－團購 {ch_total:,}</text>' if ch_total else ""))
    if sold_out_all and sold_out_all <= D(SEASON_END):
        s.append(f'<circle cx="{X(sold_out_all):.1f}" cy="{Y(stock_px):.1f}" r="4.5" fill="{GOLD}"/><text x="{X(sold_out_all):.1f}" y="{Y(stock_px) + 18:.1f}" text-anchor="middle" font-size="11.5" font-weight="700" fill="{INK}">{sold_out_all.month}/{sold_out_all.day} 全部賣完</text>')
    s.append(f'<line x1="{X(D(launch)):.1f}" y1="{Y(0):.1f}" x2="{X(D(CLOSE)):.1f}" y2="{Y(be):.1f}" stroke="{INK}" stroke-width="1" stroke-dasharray="5 4"/>'
             f'<circle cx="{X(D(CLOSE)):.1f}" cy="{Y(be):.1f}" r="3" fill="{INK}"/>'
             f'<text x="{X(D(CLOSE)) + 6:.1f}" y="{Y(be) + 14:.1f}" font-size="11" fill="{INK}">{D(CLOSE).month}/{D(CLOSE).day} 損益兩平 {fmt(be)}</text>')
    cpts = [(X(D(x["d"])), Y(x["cum"])) for x in days if x["d"] >= (x0.isoformat())]
    s.append('<path d="' + " ".join(("M" if j == 0 else "L") + f"{px:.1f},{py:.1f}" for j, (px, py) in enumerate(cpts)) + f'" fill="none" stroke="{GOLD}" stroke-width="2.8"/>')
    pp = [(X(d), Y(v)) for d, v in sorted(proj_total.items())]
    s.append('<path d="' + " ".join(("M" if j == 0 else "L") + f"{px:.1f},{py:.1f}" for j, (px, py) in enumerate(pp)) + f'" fill="none" stroke="{GOLD}" stroke-width="1.6" stroke-dasharray="2 4"/>')
    s.append(f'<circle cx="{cpts[-1][0]:.1f}" cy="{cpts[-1][1]:.1f}" r="4" fill="{GOLD}"/>'
             f'<text x="{cpts[-1][0] - 8:.1f}" y="{cpts[-1][1] - 9:.1f}" text-anchor="end" font-size="12" font-weight="700" fill="{INK}">{D(last).month}/{D(last).day} 累計 {total:,}（{total / delivered * 100:.1f}%）</text>')
    py_end = Y(min(p_end, stock_px)) + 4
    if abs(py_end - Y(stock_px)) < 16: py_end = Y(stock_px) + 28
    s.append(f'<text x="{X(D(SEASON_END)) + 6:.1f}" y="{py_end:.1f}" font-size="11" fill="{MUTED}">{D(SEASON_END).month}/{D(SEASON_END).day} 推估 {fmt(min(p_end, stock_px))}</text>')
    for m in ["2026-11-01", "2026-12-01", "2027-01-01", "2027-02-01", "2027-03-01", SEASON_END]:
        dd = D(m)
        s.append(f'<line x1="{X(dd):.1f}" x2="{X(dd):.1f}" y1="{base}" y2="{base + 5}" stroke="{INK}"/><text x="{X(dd):.1f}" y="{base + 18}" text-anchor="middle" font-size="10.5" fill="{INK}">{dd.month}/{dd.day}</text>')
    s.append(f'<line x1="{L}" x2="{L + pw_}" y1="{base}" y2="{base}" stroke="{INK}" stroke-width="0.8"/></svg>')
    chart2 = "".join(s)

    W, H, L, R, T, B = 920, 230, 44, 90, 26, 36
    pw_, ph = W - L - R, H - T - B; base = T + ph
    nw = len(weeks)
    vals = [v for w in weeks for v in w["g"] if v is not None]
    ymax = max(100, (int(max(vals)) // 100 + 1) * 100)
    X = lambda i: L + (i + 0.5) / nw * pw_
    Y = lambda v: base - v / ymax * ph
    s = [f'<svg viewBox="0 0 {W} {H}" font-family="{FF}">']
    for v in range(100, ymax + 1, 100):
        s.append(f'<line x1="{L}" x2="{L + pw_}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{LIGHT}" stroke-width="0.6"/>'
                 f'<text x="{L - 6}" y="{Y(v) + 4:.1f}" text-anchor="end" font-size="10.5" fill="{MUTED}">{v}</text>')
    for g in range(3):
        pts = [(X(i), Y(w["g"][g])) for i, w in enumerate(weeks) if w["g"][g] is not None]
        if not pts: continue
        s.append('<path d="' + " ".join(("M" if j == 0 else "L") + f"{px:.1f},{py:.1f}" for j, (px, py) in enumerate(pts)) + f'" fill="none" stroke="{LINE[g]}" stroke-width="2.4"/>')
        for px, py in pts:
            s.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.2" fill="{LINE[g]}"/>')
        last_v = [w["g"][g] for w in weeks if w["g"][g] is not None][-1]
        s.append(f'<text x="{pts[-1][0] + 10:.1f}" y="{pts[-1][1] + 4:.1f}" font-size="11.5" font-weight="700" fill="{INK}">{GROUPS[g]} {round(last_v)}</text>')
    for i, w in enumerate(weeks):
        s.append(f'<text x="{X(i):.1f}" y="{base + 16}" text-anchor="middle" font-size="10.5" fill="{INK}">{w["mon"].month}/{w["mon"].day} 週</text>')
    s.append(f'<line x1="{L}" x2="{L + pw_}" y1="{base}" y2="{base}" stroke="{INK}" stroke-width="0.8"/></svg>')
    chart3 = "".join(s)

    W, H, L, R, T, B = 920, 260, 56, 170, 20, 40
    pw_, ph = W - L - R, H - T - B; base = T + ph
    x0 = D(launch) - dt.timedelta(days=2); span = (D(CLOSE) - x0).days
    X = lambda d: L + (d - x0).days / span * pw_
    ymax = (int(per_stock) // 5000 + 1) * 5000
    Y = lambda v: base - v / ymax * ph
    col = {"a": "#8C8C8C", "b": GOLD}
    s = [f'<svg viewBox="0 0 {W} {H}" font-family="{FF}">']
    for v in range(5000, ymax + 1, 5000):
        s.append(f'<line x1="{L}" x2="{L + pw_}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{LIGHT}" stroke-width="0.6"/><text x="{L - 6}" y="{Y(v) + 4:.1f}" text-anchor="end" font-size="10.5" fill="{MUTED}">{v:,}</text>')
    s.append(f'<line x1="{L}" x2="{L + pw_}" y1="{Y(per_stock):.1f}" y2="{Y(per_stock):.1f}" stroke="{INK}" stroke-width="0.8"/><text x="{L + 4}" y="{Y(per_stock) - 5:.1f}" font-size="11" fill="{INK}">每支交貨 {int(per_stock):,}</text>')
    for si in sku_info:
        pts = [(X(d), Y(v)) for d, v in si["series"] if d >= x0]
        s.append('<path d="' + " ".join(("M" if j == 0 else "L") + f"{px:.1f},{py:.1f}" for j, (px, py) in enumerate(pts)) + f'" fill="none" stroke="{col[si["k"]]}" stroke-width="2.6"/>')
        pp = [(X(d), Y(v)) for d, v in si["path"]]
        s.append('<path d="' + " ".join(("M" if j == 0 else "L") + f"{px:.1f},{py:.1f}" for j, (px, py) in enumerate(pp)) + f'" fill="none" stroke="{col[si["k"]]}" stroke-width="1.6" stroke-dasharray="2 4"/>')
        if si["out"] and si["out"] <= D(CLOSE):
            s.append(f'<circle cx="{X(si["out"]):.1f}" cy="{Y(si["stock"]):.1f}" r="4.5" fill="{col[si["k"]]}"/><text x="{X(si["out"]):.1f}" y="{Y(si["stock"]) + 18:.1f}" text-anchor="middle" font-size="11.5" font-weight="700" fill="{INK}">{si["out"].month}/{si["out"].day} 斷貨</text>')
        end_v = min(si["at_close"], si["stock"])
        lab = f'{si["name"].split("（")[0]} {D(CLOSE).month}/{D(CLOSE).day} ' + (f'缺 {round(si["at_close"] - si["stock"]):,}' if si["at_close"] > si["stock"] else f'剩 {round(si["stock"] - si["at_close"]):,}')
        s.append(f'<text x="{L + pw_ + 6}" y="{Y(end_v) + (14 if si["k"] == "a" else -4):.1f}" font-size="11" font-weight="700" fill="{INK}">{lab}</text>')
    for m in ["2026-11-01", "2026-12-01", "2027-01-01", "2027-02-01", "2027-03-01", CLOSE]:
        dd = D(m)
        s.append(f'<line x1="{X(dd):.1f}" x2="{X(dd):.1f}" y1="{base}" y2="{base + 5}" stroke="{INK}"/><text x="{X(dd):.1f}" y="{base + 18}" text-anchor="middle" font-size="10.5" fill="{INK}">{dd.month}/{dd.day}</text>')
    s.append(f'<line x1="{L}" x2="{L + pw_}" y1="{base}" y2="{base}" stroke="{INK}" stroke-width="0.8"/>')
    lg = L + 4; lt = Y(per_stock) + 40
    s.append(f'<line x1="{lg}" x2="{lg + 22}" y1="{lt}" y2="{lt}" stroke="{GOLD}" stroke-width="2.6"/><text x="{lg + 26}" y="{lt + 4}" font-size="11" fill="{INK}">雞白湯</text>'
             f'<line x1="{lg + 80}" x2="{lg + 102}" y1="{lt}" y2="{lt}" stroke="#8C8C8C" stroke-width="2.6"/><text x="{lg + 106}" y="{lt + 4}" font-size="11" fill="{INK}">花膠</text></svg>')
    chart4 = "".join(s)
    sku_rows = "".join(
        f'<tr><td>{si["name"]}</td><td class="num">{int(si["ch"]):,}</td><td class="num">{int(si["stock"]):,}</td><td class="num">{si["cum"]:,}</td><td class="num">{si["cum"] / si["stock"] * 100:.1f}%</td>'
        f'<td class="num">{round(si["g"][0])}</td><td class="num">{round(si["g"][1])}</td><td class="num">{round(si["g"][2])}</td><td class="num">{round(si["avg"])}</td>'
        f'<td class="num">{si["out"].month}/{si["out"].day}</td>'
        f'<td class="num">{("缺 " + format(round(si["at_close"] - si["stock"]), ",")) if si["at_close"] > si["stock"] else ("剩 " + format(round(si["stock"] - si["at_close"]), ","))}</td></tr>'
        for si in sku_info)

    rows = []
    prev = None
    for i, w in enumerate(weeks, 1):
        avg = w["t"] / w["n"]
        chg = "—" if prev is None else (f"+{(avg / prev - 1) * 100:.0f}%" if avg >= prev else f"({(1 - avg / prev) * 100:.0f}%)")
        gcells = "".join(f'<td class="num">{"—" if v is None else round(v)}</td>' for v in w["g"])
        rows.append(f'<tr><td>第 {i} 週</td><td>{w["s"].month}/{w["s"].day}–{w["e"].month}/{w["e"].day}{"（" + str(w["n"]) + " 天）" if w["n"] < 7 else ""}</td>'
                    f'<td class="num">{w["a"]:,}</td><td class="num">{w["b"]:,}</td><td class="num">{w["t"]:,}</td>{gcells}<td class="num">{avg:.0f}</td><td class="num">{chg}</td>'
                    f'<td class="num">{w["cum"]:,}</td><td class="num">{w["cum"] / delivered * 100:.1f}%</td></tr>')
        prev = avg

    status = "持平於" if round(avg7) == round(need_be) else ("高於" if on_track else "低於")
    cl = f"{D(CLOSE).month}/{D(CLOSE).day}"
    so_txt = (f"第一批（含團購）在 {sold_out_all.month}/{sold_out_all.day} 全部賣完" if sold_out_all and sold_out_all <= D(CLOSE)
              else f"{cl} 時含團購累計 {fmt(min(p_close, stock_px) + ch_total)} 包（{(min(p_close, stock_px) + ch_total) / delivered * 100:.0f}%）")
    verdict = (f"全聯最近 7 天日均 {round(avg7)} 包，{status}在 {cl} 結算前達到損益兩平所需的 {round(need_be)} 包／日"
               f"；照週一二 {round(g_avg[0])}、週三至五 {round(g_avg[1])}、週六日 {round(g_avg[2])} 的速度，{so_txt}。")
    page = f"""<!doctype html>
<html lang="zh-Hant"><head><meta charset="utf-8"><link rel="stylesheet" href="report.css">
<title>銷售追蹤 至 {last}</title></head><body>
<div class="doc-head">
  <div class="doc-title">銷售追蹤：{D(last).month}/{D(last).day} 止累計 {all_sold:,} 包，{all_sold / delivered * 100:.1f}%</div>
  <div class="doc-sub">{html.escape(verdict)}</div>
</div>
<div class="verify">
  <div class="v"><div class="lab">累計售出（含團購）</div><div class="num">{all_sold:,} 包</div><div class="sub">交貨 {delivered:,} 包的 {all_sold / delivered * 100:.1f}%</div><div class="ok">全聯 {total:,}（花膠 {ta:,}、干貝 {tb:,}）{f"＋團購 {ch_total:,}" if ch_total else ""}</div></div>
  <div class="v"><div class="lab">最近 7 天：一二／三至五／六日</div><div class="num">{round(g_avg[0])}／{round(g_avg[1])}／{round(g_avg[2])}</div><div class="sub">包／日；整週日均 {round(avg7)}</div><div class="ok">{last7[0]["d"][5:].replace("-", "/")}–{last[5:].replace("-", "/")}</div></div>
  <div class="v"><div class="lab">{cl} 結算前損益兩平所需</div><div class="num">{round(need_be)} 包／日</div><div class="sub">全聯需賣到 {fmt(be)} 包{f"（已計團購實收 {fmt(ch_rev)}）" if ch_total else ""}</div><div class="ok">實際均價 ${P:.1f}，剩 {left_close} 天</div></div>
  <div class="v"><div class="lab">照目前速度全部賣完</div><div class="num">{(str(sold_out_all.month) + "/" + str(sold_out_all.day)) if sold_out_all else "—"}</div><div class="sub">兩支都賣完的日期；{"、".join(si["name"].split("（")[0] + " " + str(si["out"].month) + "/" + str(si["out"].day) for si in sorted(sku_info, key=lambda x: x["out"]))}</div><div class="ok">全聯還剩 {stock_px - total:,} 包；結算日 {D(CLOSE).year}/{cl}</div></div>
</div>
<h2 class="sec">每日銷量與分時段平均</h2>
<div class="chartbox">{chart1}</div>
<div class="cap">包／日；每週分三段畫出平均：週一二（灰線）、週三至五（黑線）、週六日（金線），數字為最近一週。虛線是在 {cl} 結算前達損益兩平所需的日均。</div>
<h2 class="sec">分時段日均：每週走勢</h2>
<div class="chartbox">{chart3}</div>
<div class="cap">包／日；週一起算，開賣週從 {D(launch).month}/{D(launch).day} 算起，最後一週只計已有資料的天數。</div>
<h2 class="sec">累計銷量對照目標</h2>
<div class="chartbox">{chart2}</div>
<div class="cap">包；金線是全聯累計，上方黑線是全聯可賣量（交貨扣掉團購已出貨）；黑虛線是從開賣到 {cl} 達損益兩平的進度線（已計團購實收），金點線是兩支各自照最近 7 天三個時段的日均推估後相加，某一支賣完後只剩另一支在賣。</div>
<h2 class="sec">兩支分開看：誰先斷貨</h2>
<div class="tcap">包；每支交貨 {int(per_stock):,}，扣掉團購等其他渠道已出貨後為全聯可賣量；售完日與 {cl} 剩貨／缺口照最近 7 天三個時段的日均推估</div>
<table class="fin"><thead><tr><th>品項</th><th class="num">其他渠道已出</th><th class="num">全聯可賣</th><th class="num">全聯累計</th><th class="num">售罄率</th><th class="num">一二日均</th><th class="num">三至五日均</th><th class="num">六日日均</th><th class="num">週日均</th><th class="num">照目前速度售完</th><th class="num">{cl} 剩貨／缺口</th></tr></thead>
<tbody>{sku_rows}</tbody></table>
<div class="chartbox" style="margin-top:10px">{chart4}</div>
<div class="cap">包；實線為實際累計，點線為照目前速度推到 {cl}，到頂即斷貨。</div>
<h2 class="sec">每週銷量</h2>
<div class="tcap">包；週一起算；較前週以週日均比較，下降以括號表示</div>
<table class="fin"><thead><tr><th>週次</th><th>日期</th><th class="num">花膠</th><th class="num">干貝</th><th class="num">合計</th><th class="num">一二日均</th><th class="num">三至五日均</th><th class="num">六日日均</th><th class="num">週日均</th><th class="num">較前週</th><th class="num">累計</th><th class="num">售罄率</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
<div class="foot">來源：{html.escape(doc.get("fileName", ""))}。損益兩平以《雞湯大叔_兩支18000_常溫_V7》費率、各 13,000 包、實際加權售價計算，不計逆物流。本文件僅供內部管理使用。</div>
</body></html>"""
    open(out, "w", encoding="utf-8").write(page)
    print(json.dumps({"last": last, "total": total, "avg7": round(avg7), "g": [round(v) for v in g_avg],
                      "need_be": round(need_be), "be": round(be), "sold_out_all": sold_out_all.isoformat() if sold_out_all else None, "all_sold": all_sold, "p_close": round(min(p_close, stock_px)), "p_end": round(min(p_end, stock_px))}, ensure_ascii=False))

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 26000, sys.argv[4] if len(sys.argv) > 4 else None)
