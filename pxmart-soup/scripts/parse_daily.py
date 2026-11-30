#!/usr/bin/env python3
"""Parse 全聯「雞湯大叔每日銷量統計表」into the calculator's data documents.

Usage: parse_daily.py <workbook.xlsx> <out_dir> <updatedAt ISO>
Writes daily.json and sales.json (artifact db documents actuals/daily, actuals/sales).

Sheets named YYYYMM hold dates across one row and one product per row (rows with a
numeric barcode). Price per day comes from the sheet's period table when it has one
(e.g. 11/1-11/5 | 單價, 11/6-11/19 | 單價 ...), else from the row's 價格 column.
"""
import sys, os, re, json, datetime as dt
import openpyxl

def periods(grid, year):
    out = {}
    for i, r in enumerate(grid):
        cells = [str(v).strip() if v is not None else "" for v in r]
        spans = [(j, m) for j, c in enumerate(cells) for m in [re.match(r"^(\d{1,2})/(\d{1,2})\s*[-–~]\s*(\d{1,2})/(\d{1,2})$", c)] if m]
        if not spans:
            continue
        for r2 in grid[i + 1:]:
            name = next((str(v).strip() for v in r2 if isinstance(v, str) and re.search(r"[一-鿿]", v)), None)
            if not name:
                break
            for j, m in spans:
                price = r2[j + 1] if j + 1 < len(r2) else None
                if not isinstance(price, (int, float)):
                    continue
                a = dt.date(year, int(m.group(1)), int(m.group(2)))
                b = dt.date(year, int(m.group(3)), int(m.group(4)))
                d = a
                while d <= b:
                    out[(d.isoformat(), name)] = float(price)
                    d += dt.timedelta(days=1)
    return out

def main(path, out_dir, stamp):
    wb = openpyxl.load_workbook(path, data_only=True)
    rows, notes = [], []
    for ws in wb:
        if not re.match(r"^\d{6}$", ws.title):
            continue
        year = int(ws.title[:4])
        g = list(ws.iter_rows(values_only=True))
        h = next((i for i, r in enumerate(g) if sum(isinstance(v, dt.datetime) for v in r) >= 7), None)
        if h is None:
            continue
        dates = g[h]
        pcol = next((j for r in g[:h + 1] for j, v in enumerate(r) if v and "價" in str(v)), None)
        per = periods(g, year)
        for r in g[h + 1:]:
            if len(r) < 3 or not isinstance(r[1], (int, float)) and not (isinstance(r[1], str) and r[1].strip().isdigit()):
                continue
            name = str(r[2]).strip()
            base = r[pcol] if pcol is not None and isinstance(r[pcol], (int, float)) else None
            for j, d in enumerate(dates):
                if isinstance(d, dt.datetime) and isinstance(r[j], (int, float)) and r[j]:
                    iso = d.date().isoformat()
                    price = per.get((iso, name), base)
                    rows.append({"d": iso, "sku": name, "qty": int(r[j]), "price": price})
        if per:
            ps = sorted(set((k[0][:7], v) for k, v in per.items()))
            notes.append(ws.title + " 價格分段：" + "、".join(str(int(v) if v == int(v) else v) for _, v in sorted(set((p, v) for p, v in ps))))
    rows.sort(key=lambda x: (x["d"], x["sku"]))
    last = rows[-1]["d"]
    src = "雞湯大叔每日銷量統計表-115年度.xlsx（Google 雲端，資料至 " + last + "）"
    json.dump({"rows": rows, "fileName": src, "updatedAt": stamp}, open(os.path.join(out_dir, "daily.json"), "w"), ensure_ascii=False)
    mon = {}
    for x in rows:
        k = (x["d"][:7], x["sku"], x["price"])
        mon[k] = mon.get(k, 0) + x["qty"]
    sales = [{"month": k[0], "sku": k[1], "qty": v, "ret": 0, "price": k[2]} for k, v in sorted(mon.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2] or 0))]
    json.dump({"rows": sales, "fileName": "由逐日彙總（" + src + "）", "updatedAt": stamp}, open(os.path.join(out_dir, "sales.json"), "w"), ensure_ascii=False)
    tot = {}
    for x in rows:
        tot[x["d"]] = tot.get(x["d"], 0) + x["qty"]
    by = {}
    for x in rows:
        by[x["sku"]] = by.get(x["sku"], 0) + x["qty"]
    print(json.dumps({"last": last, "rows": len(rows), "cum": sum(tot.values()), "by_sku": by, "notes": notes,
                      "last14": [[d, tot[d]] for d in sorted(tot)[-14:]]}, ensure_ascii=False))

if __name__ == "__main__":
    main(*sys.argv[1:4])
