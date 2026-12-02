"""한빛식당(가상) 점심 기록 — 피봇 표와 대시보드.

실행: uv run python scripts/lunch_dashboard.py
입력: workbench/day3/outputs/lunch_clean.csv (+ 예보관 · 공식은 scripts/lunch_page.py 의 함수를 그대로 씀)
출력: workbench/day3/outputs/lunch_pivot.md       — pandas로 계산한 기본 피봇 3개(검산용)
      workbench/day3/outputs/lunch_dashboard.html — 행 · 열 · 측정값을 골라 보는 피봇 대시보드(파일 하나)
"""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lunch_page import (ACCENT, WARN, belief_check, fit_forecasters, load_clean,  # noqa: E402
                        next_week, scorecard)

ROOT = Path(__file__).resolve().parents[1]
OUT_MD = ROOT / "workbench/day3/outputs/lunch_pivot.md"
OUT_HTML = ROOT / "workbench/day3/outputs/lunch_dashboard.html"

WD_ORDER = ["월", "화", "수", "목", "금"]
WEATHER_ORDER = ["맑음", "흐림", "비", "눈", "모름"]
TEMP_ORDER = ["5도 미만", "5–15도", "15–25도", "25–31도", "31도 이상", "모름"]


def temp_band(t):
    if pd.isna(t):
        return "모름"
    if t < 5:
        return "5도 미만"
    if t < 15:
        return "5–15도"
    if t < 25:
        return "15–25도"
    if t < 31:
        return "25–31도"
    return "31도 이상"


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d["월"] = d["날짜"].str[:7]
    d["기온대"] = d["최고기온"].map(temp_band)
    d["월급날구분"] = d["월급날"].map({0: "보통", 1: "월급날"})
    d["날 종류"] = "보통 날"
    d.loc[d["행사"] != "없음", "날 종류"] = "행사 날"
    d.loc[d["월급날"] == 1, "날 종류"] = "월급날"
    return d


def pivot(d: pd.DataFrame, row: str, col: str, rows=None, cols=None) -> pd.DataFrame:
    p = d.pivot_table(index=row, columns=col, values="per100", aggfunc="mean")
    n = d.pivot_table(index=row, columns=col, values="per100", aggfunc="count")
    if rows:
        p, n = p.reindex([r for r in rows if r in p.index]), n.reindex([r for r in rows if r in n.index])
    if cols:
        p, n = p[[c for c in cols if c in p.columns]], n[[c for c in cols if c in n.columns]]
    p["전체"] = d.groupby(row)["per100"].mean()
    n["전체"] = d.groupby(row)["per100"].count()
    return p.round(1), n.fillna(0).astype(int)


def pivot_md(title: str, p: pd.DataFrame, n: pd.DataFrame) -> list[str]:
    cols = list(p.columns)
    out = [f"### {title}", "", f"| {p.index.name} | " + " | ".join(cols) + " |",
           "|---|" + "---:|" * len(cols)]
    for r in p.index:
        cells = []
        for c in cols:
            v, k = p.loc[r, c], n.loc[r, c]
            cells.append("—" if pd.isna(v) else f"{v:.1f} ({k})")
        out.append(f"| {r} | " + " | ".join(cells) + " |")
    return out + [""]


def main() -> None:
    raw = load_clean()
    d = prepare(raw)
    plain = d[(d["행사"] == "없음") & (d["월급날"] == 0)]

    # ---- pandas 피봇(검산용 기록) ----
    menu_order = list(plain.groupby("메인메뉴")["per100"].mean().sort_values(ascending=False).index)
    p1 = pivot(plain, "요일", "날씨", WD_ORDER, WEATHER_ORDER)
    p2 = pivot(plain, "메인메뉴", "요일", menu_order, WD_ORDER)
    p3 = pivot(d, "날 종류", "요일", ["보통 날", "행사 날", "월급날"], WD_ORDER)
    monthly = d.groupby("월").agg(날수=("식수", "size"), 출근예정=("출근예정", "mean"),
                                 식수=("식수", "mean"), per100=("per100", "mean")).round(1)
    L = ["# 한빛식당(가상) — 피봇 표", "",
         "- 데이터: `workbench/day3/outputs/lunch_clean.csv` · 코드: `scripts/lunch_dashboard.py`",
         "- 값 = 출근 100명당 식수 평균(괄호 = 날 수). 대시보드의 같은 칸과 같은 숫자여야 함(검산용).",
         "- 피봇 1 · 2는 보통 날(행사 없고 월급날 아님)만, 피봇 3은 모든 날.", ""]
    L += pivot_md("피봇 1 — 요일 × 날씨(보통 날)", *p1)
    L += pivot_md("피봇 2 — 메뉴 × 요일(보통 날)", *p2)
    L += pivot_md("피봇 3 — 날 종류 × 요일(모든 날)", *p3)
    L += ["### 월별 요약(모든 날)", "", "| 월 | 날 수 | 출근예정 평균 | 식수 평균 | 100명당 |", "|---|---:|---:|---:|---:|"]
    for m, r in monthly.iterrows():
        L.append(f"| {m} | {int(r['날수'])} | {r['출근예정']:.1f} | {r['식수']:.1f} | {r['per100']:.1f} |")
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")

    # ---- 대시보드 숫자(예보 페이지와 같은 함수) ----
    bc = belief_check(raw)
    fc = fit_forecasters(raw)
    sc = scorecard(raw, fc)
    nw = next_week(raw, fc, bc)
    kpi = {
        "days": len(d), "start": d["날짜"].min(), "end": d["날짜"].max(),
        "meal": round(float(d["식수"].mean()), 1), "per100": round(float(d["per100"].mean()), 1),
        "plain_per100": round(float(plain["per100"].mean()), 1),
        "ai_mae": sc["summary"]["ai"]["mae"], "f_mae": float(sc["summary"]["formula"]["mae"]),
        "pick": sc["pick"], "ai_short_days": sc["summary"]["ai"]["short_days"],
        "f_short_days": sc["summary"]["formula"]["short_days"],
        "week_prep": sum(x["prep"] for x in nw["days"]),
        "week_formula": sum(x["formula"] for x in nw["days"]),
    }
    rows = [{"날짜": r["날짜"], "요일": r["요일"], "날씨": r["날씨"], "기온대": r["기온대"],
             "메인메뉴": r["메인메뉴"], "행사": r["행사"], "월급날": r["월급날구분"], "날 종류": r["날 종류"],
             "월": r["월"], "출근예정": int(r["출근예정"]), "식수": int(r["식수"])}
            for _, r in d.iterrows()]
    orders = {"요일": WD_ORDER, "날씨": WEATHER_ORDER, "기온대": TEMP_ORDER,
              "메인메뉴": list(d.groupby("메인메뉴")["per100"].mean().sort_values(ascending=False).index),
              "행사": ["없음"] + sorted(x for x in d["행사"].unique() if x != "없음"),
              "월급날": ["보통", "월급날"], "날 종류": ["보통 날", "행사 날", "월급날"],
              "월": sorted(d["월"].unique())}
    payload = json.dumps({"rows": rows, "orders": orders, "kpi": kpi}, ensure_ascii=False,
                         sort_keys=True).replace("</", "<\\/")
    OUT_HTML.write_text(HTML.replace("__DATA__", payload).replace("__ACCENT__", ACCENT)
                        .replace("__WARN__", WARN), encoding="utf-8")

    print("피봇 1 요일×날씨(보통 날) 100명당:")
    print(p1[0].to_string())
    print(f"KPI: {kpi}")
    print(f"→ {OUT_MD.relative_to(ROOT)} · {OUT_HTML.relative_to(ROOT)}")


HTML = r"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>한빛식당 피봇 대시보드</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;700&display=swap" rel="stylesheet">
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<style>
:root { --bg:#f5f6f8; --card:#fff; --ink:#1f2937; --sub:#5b6472; --line:#e5e7eb; --grid:#eef0f3;
        --accent:__ACCENT__; --warn:__WARN__; --seq-lo:#ecf4f7; --seq-hi:#0c586f; --few1:#f3f4f6; --few2:#e6e8eb;
        --muted-bar:#c9ced6; --ref:#9ca3af; --ctl-bg:#fff; --ctl-line:#c9ced6; --tip-bg:#1f2937; --tip-ink:#fff;
        --empty:#b5bac2; color-scheme:light; }
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) { --bg:#121417; --card:#1b1e23; --ink:#e7e9ec; --sub:#a3aab4; --line:#2c3138;
    --grid:#2a2f36; --accent:#5bb8d6; --warn:#f08a5d; --seq-lo:#23292f; --seq-hi:#7fd0ea; --few1:#22262c; --few2:#2c3138;
    --muted-bar:#4a515b; --ref:#6b7380; --ctl-bg:#22262c; --ctl-line:#3a4048; --tip-bg:#e7e9ec; --tip-ink:#121417;
    --empty:#5a616b; color-scheme:dark; }
}
:root[data-theme="dark"] { --bg:#121417; --card:#1b1e23; --ink:#e7e9ec; --sub:#a3aab4; --line:#2c3138;
  --grid:#2a2f36; --accent:#5bb8d6; --warn:#f08a5d; --seq-lo:#23292f; --seq-hi:#7fd0ea; --few1:#22262c; --few2:#2c3138;
  --muted-bar:#4a515b; --ref:#6b7380; --ctl-bg:#22262c; --ctl-line:#3a4048; --tip-bg:#e7e9ec; --tip-ink:#121417;
  --empty:#5a616b; color-scheme:dark; }
* { box-sizing:border-box; }
html,body { margin:0; background:var(--bg); color:var(--ink); }
body { font-family:'Noto Sans KR',sans-serif; font-size:16px; line-height:1.55; word-break:keep-all; overflow-wrap:anywhere; }
.wrap { max-width:1120px; margin:0 auto; padding:24px 16px 48px; }
header h1 { font-size:26px; margin:0 0 4px; }
header p { margin:0; color:var(--sub); font-size:15px; }
h2 { font-size:19px; margin:0 0 4px; }
.lead { margin:0 0 12px; color:var(--sub); font-size:14px; }
.card { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:16px; min-width:0; }
.kpis { display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; margin:20px 0; }
.kpi .lab { font-size:14px; color:var(--sub); }
.kpi .val { font-size:28px; font-weight:700; line-height:1.2; font-variant-numeric:tabular-nums; }
.kpi .val small { font-size:16px; font-weight:400; color:var(--sub); margin-left:4px; }
.kpi .sub { font-size:14px; color:var(--sub); }
.kpi.win .val { color:var(--accent); }
.filters { display:flex; flex-wrap:wrap; gap:10px 16px; align-items:flex-end; margin-bottom:12px; }
.filters label { display:flex; flex-direction:column; font-size:14px; color:var(--sub); gap:2px; }
select { font:inherit; font-size:15px; padding:6px 8px; border:1px solid var(--ctl-line); border-radius:8px; background:var(--ctl-bg); color:var(--ink); min-width:120px; }
.chk { flex-direction:row !important; align-items:center; gap:6px !important; color:var(--ink) !important; padding-bottom:6px; }
.tablewrap { overflow-x:auto; -webkit-overflow-scrolling:touch; }
table.pv { border-collapse:separate; border-spacing:2px; font-size:14px; font-variant-numeric:tabular-nums; min-width:100%; }
.pv th { font-weight:700; text-align:center; padding:6px 8px; white-space:nowrap; color:var(--sub); }
.pv th.rh { text-align:left; color:var(--ink); position:sticky; left:0; background:var(--card); z-index:1; }
.pv td { text-align:center; padding:6px 8px; border-radius:4px; min-width:64px; cursor:default; }
.pv td .n { display:block; font-size:14px; opacity:.75; }
.pv td.few { background:repeating-linear-gradient(135deg,var(--few1) 0 6px,var(--few2) 6px 8px) !important; color:var(--sub) !important; }
.pv td.empty { color:var(--empty); }
.pv tr.tot td, .pv td.tot { font-weight:700; }
.scale { display:flex; align-items:center; gap:8px; font-size:14px; color:var(--sub); margin-top:10px; flex-wrap:wrap; }
.scale .bar { width:160px; height:10px; border-radius:5px; }
.scale .few { width:18px; height:12px; border-radius:3px; background:repeating-linear-gradient(135deg,var(--few1) 0 6px,var(--few2) 6px 8px); }
.grid2 { display:grid; grid-template-columns:repeat(auto-fit,minmax(320px,1fr)); gap:16px; margin-top:16px; }
.chartbox { position:relative; height:300px; }
#tip { position:fixed; pointer-events:none; background:var(--tip-bg); color:var(--tip-ink); font-size:14px; padding:6px 10px;
       border-radius:6px; display:none; z-index:10; max-width:260px; }
.notes { font-size:14px; color:var(--sub); margin-top:20px; }
.notes li { margin:2px 0; }
</style></head>
<body><div class="wrap">
<header><h1>한빛식당 피봇 대시보드</h1>
<p id="intro"></p></header>

<div class="kpis" id="kpis"></div>

<section class="card">
  <h2>피봇 — 골라서 나눠 보기</h2>
  <p class="lead">행과 열을 고르면 칸마다 평균을 냄. 진할수록 큰 값. 칸에 마우스를 올리면 자세히 보임.</p>
  <div class="filters">
    <label>측정값<select id="measure">
      <option value="per100">출근 100명당 식수</option><option value="meal">하루 평균 식수(명)</option>
      <option value="att">하루 평균 출근예정(명)</option><option value="n">날 수</option></select></label>
    <label>행<select id="rowDim"></select></label>
    <label>열<select id="colDim"></select></label>
    <label>기간<select id="period"><option value="all">전체</option></select></label>
    <label class="chk"><input type="checkbox" id="plain" checked> 보통 날만(행사 없고 월급날 아님)</label>
  </div>
  <div class="tablewrap"><table class="pv" id="pv"></table></div>
  <div class="scale"><span id="lo"></span><span class="bar" id="scalebar"></span><span id="hi"></span>
    <span class="few"></span><span>날 3일 미만(우연일 수 있음)</span></div>
</section>

<div class="grid2">
  <section class="card"><h2 id="barTitle">행별 전체</h2><p class="lead" id="barLead"></p>
    <div class="chartbox"><canvas id="barChart"></canvas></div></section>
  <section class="card"><h2 id="lineTitle">월별 추이</h2><p class="lead">같은 거르기(기간 · 보통 날만) 적용</p>
    <div class="chartbox"><canvas id="lineChart"></canvas></div></section>
</div>

<ul class="notes">
  <li>(가상) 한빛정밀(주) 본사 구내식당 기록을 정제한 표(<code>lunch_clean.csv</code>)로 계산함. 실제 회사 자료 아님.</li>
  <li>100명당 식수 = 식수 ÷ 출근예정 × 100, 날마다 낸 값의 평균(감 검증과 같은 방법).</li>
  <li>숫자가 맞는지는 <code>lunch_pivot.md</code>(pandas로 계산)의 같은 칸과 견주어 확인.</li>
  <li>함께 움직인 것을 보여 줄 뿐, 왜 그런지(원인)는 사람이 확인함. 준비량 결정은 영양사님이 함.</li>
</ul>
</div>
<div id="tip" role="tooltip"></div>
<script type="application/json" id="data">__DATA__</script>
<script>
(function () {
  var D = JSON.parse(document.getElementById('data').textContent);
  var K = D.kpi, O = D.orders;
  function tok(n) { return getComputedStyle(document.documentElement).getPropertyValue(n).trim(); }
  var ACC;
  D.rows.forEach(function (r) { r.per100 = r['식수'] / r['출근예정'] * 100; });

  // ---- 머리 · KPI ----
  document.getElementById('intro').textContent =
    '(가상) 한빛정밀(주) 본사 구내식당 · 기록 ' + K.start + ' – ' + K.end + ' · 정제 뒤 ' + K.days + '일';
  var kp = [
    ['기록한 날', K.days + '<small>일</small>', K.start.slice(0, 7) + ' – ' + K.end.slice(0, 7)],
    ['하루 평균 식수', K.meal.toFixed(1) + '<small>명</small>', '모든 날'],
    ['출근 100명당 식수', K.per100.toFixed(1) + '<small>명</small>', '보통 날만 ' + K.plain_per100.toFixed(1) + '명'],
    ['시험 20일 평균 차이 · AI', K.ai_mae.toFixed(1) + '<small>인분</small>', '우리 예보관 ' + K.pick + ' · 모자란 날 ' + K.ai_short_days + '일', 'win'],
    ['시험 20일 평균 차이 · 공식', K.f_mae.toFixed(1) + '<small>인분</small>', '영양사님 공식 · 모자란 날 ' + K.f_short_days + '일'],
    ['다음 주 준비(5일 합)', K.week_prep.toLocaleString() + '<small>인분</small>', '공식이면 ' + K.week_formula.toLocaleString() + '인분']
  ];
  document.getElementById('kpis').innerHTML = kp.map(function (k) {
    return '<div class="card kpi ' + (k[3] || '') + '"><div class="lab">' + k[0] + '</div><div class="val">' + k[1] +
      '</div><div class="sub">' + k[2] + '</div></div>';
  }).join('');

  // ---- 고르는 칸 ----
  var DIMS = ['요일', '날씨', '기온대', '메인메뉴', '행사', '월급날', '날 종류', '월'];
  var rowSel = document.getElementById('rowDim'), colSel = document.getElementById('colDim');
  DIMS.forEach(function (d) { rowSel.add(new Option(d, d)); });
  colSel.add(new Option('(나누지 않음)', ''));
  DIMS.forEach(function (d) { colSel.add(new Option(d, d)); });
  rowSel.value = '요일'; colSel.value = '날씨';
  var per = document.getElementById('period');
  per.add(new Option('앞 반(2025-10 – 2026-04)', 'h1'));
  per.add(new Option('뒤 반(2026-05 – 2026-10)', 'h2'));
  per.add(new Option('시험 전(– 2026-09-13)', 'train'));

  var MEAS = {
    per100: { lab: '출근 100명당 식수', f: function (a) { return avg(a, 'per100'); }, d: 1 },
    meal: { lab: '하루 평균 식수(명)', f: function (a) { return avg(a, '식수'); }, d: 1 },
    att: { lab: '하루 평균 출근예정(명)', f: function (a) { return avg(a, '출근예정'); }, d: 1 },
    n: { lab: '날 수', f: function (a) { return a.length; }, d: 0 }
  };
  function avg(a, k) { if (!a.length) return null; var s = 0; a.forEach(function (r) { s += r[k]; }); return s / a.length; }

  function filtered() {
    var p = per.value, plain = document.getElementById('plain').checked;
    return D.rows.filter(function (r) {
      if (plain && (r['행사'] !== '없음' || r['월급날'] !== '보통')) return false;
      if (p === 'h1' && r['날짜'] >= '2026-05-01') return false;
      if (p === 'h2' && r['날짜'] < '2026-05-01') return false;
      if (p === 'train' && r['날짜'] >= '2026-09-14') return false;
      return true;
    });
  }
  function keysOf(rows, dim) {
    var seen = {}; rows.forEach(function (r) { seen[r[dim]] = 1; });
    return (O[dim] || Object.keys(seen).sort()).filter(function (k) { return seen[k]; });
  }
  // 순차 색: 강조색 한 가지 — 밝은 쪽 → 진한 쪽
  function hex2rgb(h) { h = h.replace('#', ''); return [0, 2, 4].map(function (i) { return parseInt(h.substr(i, 2), 16); }); }
  var LO, HI;
  function rgbAt(t) { return LO.map(function (l, i) { return Math.round(l + (HI[i] - l) * t); }); }
  function shade(t) { return 'rgb(' + rgbAt(t).join(',') + ')'; }
  function inkFor(t) { var c = rgbAt(t).map(function (v) { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
    var L = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]; return L > 0.3 ? '#14181d' : '#ffffff'; }
  function readTheme() { ACC = tok('--accent'); LO = hex2rgb(tok('--seq-lo')); HI = hex2rgb(tok('--seq-hi'));
    document.getElementById('scalebar').style.background = 'linear-gradient(90deg,' + shade(0) + ',' + shade(1) + ')';
    if (typeof Chart !== 'undefined') { Chart.defaults.color = tok('--sub'); Chart.defaults.borderColor = tok('--grid'); } }

  var tip = document.getElementById('tip');
  function fmt(v, m) { return v == null ? '—' : (MEAS[m].d ? v.toFixed(1) : String(v)); }

  var bar, line;
  function render() {
    readTheme();
    var m = document.getElementById('measure').value, M = MEAS[m];
    var rd = rowSel.value, cd = colSel.value;
    var rows = filtered();
    var rk = keysOf(rows, rd), ck = cd ? keysOf(rows, cd) : [];
    var cells = [], vals = [];
    rk.forEach(function (r) {
      var line = [];
      ck.forEach(function (c) {
        var a = rows.filter(function (x) { return x[rd] === r && x[cd] === c; });
        var v = a.length ? M.f(a) : null; line.push({ v: v, n: a.length, r: r, c: c });
        if (v != null && a.length >= 3 && m !== 'n') vals.push(v);
        if (m === 'n' && a.length) vals.push(v);
      });
      var all = rows.filter(function (x) { return x[rd] === r; });
      line.push({ v: M.f(all), n: all.length, r: r, c: '전체', tot: true });
      cells.push(line);
    });
    var mn = Math.min.apply(null, vals), mx = Math.max.apply(null, vals);
    if (!vals.length) { mn = 0; mx = 1; }
    document.getElementById('lo').textContent = fmt(mn, m);
    document.getElementById('hi').textContent = fmt(mx, m);

    var h = '<thead><tr><th class="rh">' + rd + (cd ? ' \\ ' + cd : '') + '</th>' +
      ck.map(function (c) { return '<th>' + c + '</th>'; }).join('') + '<th>전체</th></tr></thead><tbody>';
    cells.forEach(function (line) {
      h += '<tr><th class="rh">' + line[0].r + '</th>';
      line.forEach(function (c) {
        if (c.v == null) { h += '<td class="empty">—</td>'; return; }
        var few = c.n < 3 && m !== 'n';
        var style = '';
        if (!few && !c.tot && mx > mn) {
          var t = (c.v - mn) / (mx - mn); style = ' style="background:' + shade(t) + ';color:' + inkFor(t) + '"';
        }
        h += '<td class="' + (few ? 'few ' : '') + (c.tot ? 'tot' : '') + '"' + style +
          ' data-tip="' + c.r + (c.c ? ' · ' + c.c : '') + '|' + M.lab + ' ' + fmt(c.v, m) + '|날 ' + c.n + '일">' +
          fmt(c.v, m) + (m !== 'n' ? '<span class="n">' + c.n + '일</span>' : '') + '</td>';
      });
      h += '</tr>';
    });
    var allRows = rows;
    h += '<tr class="tot"><th class="rh">전체</th>' + ck.map(function (c) {
      var a = allRows.filter(function (x) { return x[cd] === c; });
      return '<td data-tip="전체 · ' + c + '|' + M.lab + ' ' + fmt(M.f(a), m) + '|날 ' + a.length + '일">' + fmt(M.f(a), m) +
        (m !== 'n' ? '<span class="n">' + a.length + '일</span>' : '') + '</td>';
    }).join('') + '<td data-tip="전체|' + M.lab + ' ' + fmt(M.f(allRows), m) + '|날 ' + allRows.length + '일">' +
      fmt(M.f(allRows), m) + (m !== 'n' ? '<span class="n">' + allRows.length + '일</span>' : '') + '</td></tr></tbody>';
    document.getElementById('pv').innerHTML = h;

    // ---- 행별 전체 막대(높은 순) ----
    var tot = cells.map(function (line) { return line[line.length - 1]; })
      .filter(function (c) { return c.v != null; })
      .sort(function (a, b) { return rd === '월' ? 0 : b.v - a.v; });
    document.getElementById('barTitle').textContent = rd + '별 ' + M.lab;
    document.getElementById('barLead').textContent = (rd === '월' ? '월 순서' : '높은 순') + ' · 보통 날만: ' +
      (document.getElementById('plain').checked ? '예' : '아니오');
    var overall = M.f(allRows);
    if (typeof Chart === 'undefined') return;
    if (bar) bar.destroy();
    bar = new Chart(document.getElementById('barChart'), {
      type: 'bar',
      data: { labels: tot.map(function (c) { return c.r; }),
        datasets: [{ label: M.lab, data: tot.map(function (c) { return +fmt(c.v, m); }),
          backgroundColor: tot.map(function (c) { return c.n < 3 && m !== 'n' ? tok('--muted-bar') : ACC; }),
          borderRadius: 4, borderSkipped: 'start', barPercentage: 0.7, nDays: tot.map(function (c) { return c.n; }) }] },
      options: { indexAxis: 'y', responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false },
          tooltip: { callbacks: { label: function (it) { return M.lab + ' ' + fmt(tot[it.dataIndex].v, m) + ' · 날 ' + tot[it.dataIndex].n + '일'; } } } },
        scales: { x: { grid: { color: tok('--grid') }, ticks: { font: { size: 12 } }, beginAtZero: true },
                  y: { grid: { display: false }, ticks: { font: { size: 13 }, autoSkip: false } } } }
    });

    // ---- 월별 추이 ----
    var months = keysOf(rows, '월');
    var mv = months.map(function (k) { return M.f(rows.filter(function (x) { return x['월'] === k; })); });
    document.getElementById('lineTitle').textContent = '월별 ' + M.lab;
    if (line) line.destroy();
    line = new Chart(document.getElementById('lineChart'), {
      type: 'line',
      data: { labels: months.map(function (k) { return k.slice(2).replace('-', '.'); }),
        datasets: [{ label: M.lab, data: mv.map(function (v) { return v == null ? null : +fmt(v, m); }),
          borderColor: ACC, backgroundColor: ACC, borderWidth: 2, pointRadius: 4, pointHoverRadius: 6, tension: 0 },
          { label: '전체 평균', data: months.map(function () { return +fmt(overall, m); }), borderColor: tok('--ref'),
            borderWidth: 1, borderDash: [4, 4], pointRadius: 0 }] },
      options: { responsive: true, maintainAspectRatio: false, interaction: { mode: 'index', intersect: false },
        plugins: { legend: { labels: { font: { size: 13 }, boxWidth: 18 } } },
        scales: { x: { grid: { display: false }, ticks: { font: { size: 12 } } },
                  y: { grid: { color: tok('--grid') }, ticks: { font: { size: 12 } } } } }
    });
  }

  document.getElementById('pv').addEventListener('mousemove', function (e) {
    var td = e.target.closest('td[data-tip]');
    if (!td) { tip.style.display = 'none'; return; }
    var p = td.getAttribute('data-tip').split('|');
    tip.innerHTML = '<b>' + p[0] + '</b><br>' + p[1] + '<br>' + p[2];
    tip.style.display = 'block';
    var x = Math.min(e.clientX + 14, window.innerWidth - tip.offsetWidth - 8);
    tip.style.left = x + 'px'; tip.style.top = (e.clientY + 14) + 'px';
  });
  document.getElementById('pv').addEventListener('mouseleave', function () { tip.style.display = 'none'; });
  ['measure', 'rowDim', 'colDim', 'period', 'plain'].forEach(function (id) {
    document.getElementById(id).addEventListener('change', render);
  });
  if (window.matchMedia) { var mq = window.matchMedia('(prefers-color-scheme: dark)');
    if (mq.addEventListener) mq.addEventListener('change', render); }
  new MutationObserver(render).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  render();
})();
</script>
</body></html>
"""

if __name__ == "__main__":
    main()
