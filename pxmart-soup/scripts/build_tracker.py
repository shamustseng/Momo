#!/usr/bin/env python3
"""Build the 全聯 sales tracking sheet (HTML with inline SVG) from daily.json.

Usage: build_tracker.py <daily.json> <out.html> [delivered=26000]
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
FF = "'IBM Plex Sans','Noto Sans CJK TC',sans-serif"

def key(name): return "花膠" if "花膠" in name else "干貝"
def D(s): return dt.date.fromisoformat(s)
def fmt(n): return f"{round(n):,}"

def main(src, out, delivered=26000):
    doc = json.load(open(src, encoding="utf-8"))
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
    be = (prod_cost + delivered * 3.15 + FIXED) / (pin - fee)
    last7 = days[-7:]
    wd = [x["t"] for x in last7 if D(x["d"]).weekday() < 5]; we = [x["t"] for x in last7 if D(x["d"]).weekday() >= 5]
    wd_avg = sum(wd) / len(wd) if wd else 0; we_avg = sum(we) / len(we) if we else 0
    avg7 = sum(x["t"] for x in last7) / 7
    left_close = (D(CLOSE) - D(last)).days
    need_be = max(0, (be - total) / left_close) if left_close > 0 else 0
    need_all = max(0, (delivered - total) / left_close) if left_close > 0 else 0
    def project(to):
        n = total; d = D(last) + dt.timedelta(days=1)
        while d <= D(to):
            n += we_avg if d.weekday() >= 5 else wd_avg
            d += dt.timedelta(days=1)
        return n
    p_close, p_end = project(CLOSE), project(SEASON_END)
    on_track = avg7 >= need_be

    # weekly table from launch
    weeks = []
    ws = D(launch)
    while ws <= D(last):
        we_ = min(ws + dt.timedelta(days=6), D(last))
        xs = [x for x in days if ws.isoformat() <= x["d"] <= we_.isoformat()]
        weeks.append({"s": ws, "e": we_, "a": sum(x["a"] for x in xs), "b": sum(x["b"] for x in xs),
                      "t": sum(x["t"] for x in xs), "n": len(xs), "cum": xs[-1]["cum"]})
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
    for i, x in enumerate(xs_days):
        weekend = D(x["d"]).weekday() >= 5
        s.append(f'<rect x="{X(i) - bw / 2:.1f}" y="{Y(x["t"]):.1f}" width="{bw:.1f}" height="{base - Y(x["t"]):.1f}" fill="{"#B9B9B9" if weekend else "#D6D6D6"}"/>')
    pts = [(X(i), Y(x["ma"])) for i, x in enumerate(xs_days) if x["ma"] is not None]
    s.append('<path d="' + " ".join(("M" if j == 0 else "L") + f"{px:.1f},{py:.1f}" for j, (px, py) in enumerate(pts)) + f'" fill="none" stroke="{GOLD}" stroke-width="2.6"/>')
    s.append(f'<line x1="{L}" x2="{L + pw_}" y1="{Y(need_be):.1f}" y2="{Y(need_be):.1f}" stroke="{INK}" stroke-width="1" stroke-dasharray="5 4"/>')
    s.append(f'<text x="{L + 4}" y="{Y(need_be) - 5:.1f}" font-size="11" fill="{INK}">損益兩平所需 {round(need_be)}／日</text>')
    lx, ly = pts[-1]
    s.append(f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="4" fill="{GOLD}"/><text x="{lx - 6:.1f}" y="{ly - 9:.1f}" text-anchor="end" font-size="12" font-weight="700" fill="{INK}">7 日平均 {round(avg7)}</text>')
    for i, x in enumerate(xs_days):
        dd = D(x["d"])
        if dd.weekday() == 0 or x["d"] == launch:
            s.append(f'<text x="{X(i):.1f}" y="{base + 16}" text-anchor="middle" font-size="10.5" fill="{INK}">{dd.month}/{dd.day}</text>')
    s.append(f'<line x1="{L}" x2="{L + pw_}" y1="{base}" y2="{base}" stroke="{INK}" stroke-width="0.8"/>')
    s.append(f'<rect x="{L + pw_ - 260}" y="{T - 20}" width="10" height="10" fill="#D6D6D6"/><text x="{L + pw_ - 246}" y="{T - 11}" font-size="11" fill="{INK}">平日</text>'
             f'<rect x="{L + pw_ - 206}" y="{T - 20}" width="10" height="10" fill="#B9B9B9"/><text x="{L + pw_ - 192}" y="{T - 11}" font-size="11" fill="{INK}">週末</text>'
             f'<line x1="{L + pw_ - 150}" x2="{L + pw_ - 128}" y1="{T - 15}" y2="{T - 15}" stroke="{GOLD}" stroke-width="2.6"/><text x="{L + pw_ - 122}" y="{T - 11}" font-size="11" fill="{INK}">7 日移動平均</text>')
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
    s.append(f'<line x1="{L}" x2="{L + pw_}" y1="{Y(delivered):.1f}" y2="{Y(delivered):.1f}" stroke="{INK}" stroke-width="0.8"/>'
             f'<text x="{L + pw_ + 6}" y="{Y(delivered) + 4:.1f}" font-size="11" fill="{INK}">交貨 {delivered:,}</text>')
    s.append(f'<line x1="{X(D(launch)):.1f}" y1="{Y(0):.1f}" x2="{X(D(CLOSE)):.1f}" y2="{Y(be):.1f}" stroke="{INK}" stroke-width="1" stroke-dasharray="5 4"/>'
             f'<circle cx="{X(D(CLOSE)):.1f}" cy="{Y(be):.1f}" r="3" fill="{INK}"/>'
             f'<text x="{X(D(CLOSE)) + 6:.1f}" y="{Y(be) + 14:.1f}" font-size="11" fill="{INK}">{D(CLOSE).month}/{D(CLOSE).day} 損益兩平 {fmt(be)}</text>')
    cpts = [(X(D(x["d"])), Y(x["cum"])) for x in days if x["d"] >= (x0.isoformat())]
    s.append('<path d="' + " ".join(("M" if j == 0 else "L") + f"{px:.1f},{py:.1f}" for j, (px, py) in enumerate(cpts)) + f'" fill="none" stroke="{GOLD}" stroke-width="2.8"/>')
    s.append(f'<line x1="{cpts[-1][0]:.1f}" y1="{cpts[-1][1]:.1f}" x2="{X(D(SEASON_END)):.1f}" y2="{Y(min(p_end, delivered)):.1f}" stroke="{GOLD}" stroke-width="1.6" stroke-dasharray="2 4"/>')
    s.append(f'<circle cx="{cpts[-1][0]:.1f}" cy="{cpts[-1][1]:.1f}" r="4" fill="{GOLD}"/>'
             f'<text x="{cpts[-1][0] - 8:.1f}" y="{cpts[-1][1] - 9:.1f}" text-anchor="end" font-size="12" font-weight="700" fill="{INK}">{D(last).month}/{D(last).day} 累計 {total:,}（{total / delivered * 100:.1f}%）</text>')
    py_end = Y(min(p_end, delivered)) + 4
    if abs(py_end - Y(delivered)) < 16: py_end = Y(delivered) + 20
    s.append(f'<text x="{X(D(SEASON_END)) + 6:.1f}" y="{py_end:.1f}" font-size="11" fill="{MUTED}">{D(SEASON_END).month}/{D(SEASON_END).day} 推估 {fmt(min(p_end, delivered))}</text>')
    for m in ["2026-11-01", "2026-12-01", "2027-01-01", "2027-02-01", "2027-03-01", SEASON_END]:
        dd = D(m)
        s.append(f'<line x1="{X(dd):.1f}" x2="{X(dd):.1f}" y1="{base}" y2="{base + 5}" stroke="{INK}"/><text x="{X(dd):.1f}" y="{base + 18}" text-anchor="middle" font-size="10.5" fill="{INK}">{dd.month}/{dd.day}</text>')
    s.append(f'<line x1="{L}" x2="{L + pw_}" y1="{base}" y2="{base}" stroke="{INK}" stroke-width="0.8"/></svg>')
    chart2 = "".join(s)

    rows = []
    prev = None
    for i, w in enumerate(weeks, 1):
        avg = w["t"] / w["n"]
        chg = "—" if prev is None else (f"+{(avg / prev - 1) * 100:.0f}%" if avg >= prev else f"({(1 - avg / prev) * 100:.0f}%)")
        rows.append(f'<tr><td>第 {i} 週</td><td>{w["s"].month}/{w["s"].day}–{w["e"].month}/{w["e"].day}{"（" + str(w["n"]) + " 天）" if w["n"] < 7 else ""}</td>'
                    f'<td class="num">{w["a"]:,}</td><td class="num">{w["b"]:,}</td><td class="num">{w["t"]:,}</td><td class="num">{avg:.0f}</td><td class="num">{chg}</td>'
                    f'<td class="num">{w["cum"]:,}</td><td class="num">{w["cum"] / delivered * 100:.1f}%</td></tr>')
        prev = avg

    status = "持平於" if round(avg7) == round(need_be) else ("高於" if on_track else "低於")
    cl = f"{D(CLOSE).month}/{D(CLOSE).day}"
    verdict = (f"最近 7 天日均 {round(avg7)} 包，{status}在 {cl} 結算前達到損益兩平所需的 {round(need_be)} 包／日"
               f"；照平日 {round(wd_avg)}、週末 {round(we_avg)} 的速度，{cl} 可到 {fmt(min(p_close, delivered))} 包（{min(p_close, delivered) / delivered * 100:.0f}%）。")
    page = f"""<!doctype html>
<html lang="zh-Hant"><head><meta charset="utf-8"><link rel="stylesheet" href="report.css">
<title>全聯銷售追蹤 至 {last}</title></head><body>
<div class="doc-head">
  <div class="doc-title">全聯銷售追蹤：{D(last).month}/{D(last).day} 止累計 {total:,} 包，{total / delivered * 100:.1f}%</div>
  <div class="doc-sub">{html.escape(verdict)}</div>
</div>
<div class="verify">
  <div class="v"><div class="lab">累計售出</div><div class="num">{total:,} 包</div><div class="sub">交貨 {delivered:,} 包的 {total / delivered * 100:.1f}%</div><div class="ok">花膠 {ta:,}、干貝 {tb:,}</div></div>
  <div class="v"><div class="lab">最近 7 天日均</div><div class="num">{round(avg7)} 包</div><div class="sub">平日 {round(wd_avg)}、週末 {round(we_avg)}</div><div class="ok">{last7[0]["d"][5:].replace("-", "/")}–{last[5:].replace("-", "/")}</div></div>
  <div class="v"><div class="lab">{cl} 結算前損益兩平所需</div><div class="num">{round(need_be)} 包／日</div><div class="sub">兩平 {fmt(be)} 包（{be / delivered * 100:.1f}%）</div><div class="ok">實際均價 ${P:.1f}，剩 {left_close} 天</div></div>
  <div class="v"><div class="lab">{cl} 結算前全數賣完所需</div><div class="num">{round(need_all)} 包／日</div><div class="sub">還剩 {delivered - total:,} 包</div><div class="ok">整案結算日 {D(CLOSE).year}/{cl}</div></div>
</div>
<h2 class="sec">每日銷量與 7 日移動平均</h2>
<div class="chartbox">{chart1}</div>
<div class="cap">包／日；虛線是在 {cl} 結算前達損益兩平所需的日均，金線在虛線之上代表進度跟得上。</div>
<h2 class="sec">累計銷量對照目標</h2>
<div class="chartbox">{chart2}</div>
<div class="cap">包；黑虛線是從開賣到 {cl} 結算日達損益兩平的進度線，金點線是照最近 7 天平日／週末速度推到 {cl}。</div>
<h2 class="sec">每週銷量</h2>
<div class="tcap">包；較前週以日均比較，下降以括號表示</div>
<table class="fin"><thead><tr><th>週次</th><th>日期</th><th class="num">花膠</th><th class="num">干貝</th><th class="num">合計</th><th class="num">日均</th><th class="num">較前週</th><th class="num">累計</th><th class="num">售罄率</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
<div class="foot">來源：{html.escape(doc.get("fileName", ""))}。損益兩平以《雞湯大叔_兩支18000_常溫_V7》費率、各 13,000 包、實際加權售價計算，不計逆物流。本文件僅供內部管理使用。</div>
</body></html>"""
    open(out, "w", encoding="utf-8").write(page)
    print(json.dumps({"last": last, "total": total, "avg7": round(avg7), "wd": round(wd_avg), "we": round(we_avg),
                      "need_be": round(need_be), "be": round(be), "p_close": round(min(p_close, delivered)), "p_end": round(min(p_end, delivered))}, ensure_ascii=False))

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 26000)
