"""바이어 리스크 한눈에 — 보드 첫 화면(v1).

실행: uv run python scripts/board_page.py
입력: labs/day3/lab-d/buyer_board.csv (읽기만, UTF-8 BOM)
토큰: workbench/day3/outputs/design.md 의 토큰 표를 아래 TOKENS 에 그대로 옮김(이 값만 씀)
출력: workbench/day3/outputs/buyer_board.html (손으로 고치지 않음 — 같은 입력이면 같은 결과)
"""

import html
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "labs/day3/lab-d/buyer_board.csv"
OUT = ROOT / "workbench/day3/outputs/buyer_board.html"

# ---- design.md 토큰(이 값만 씀) ----
TOKENS = {
    # 색 6개
    "bg": "#F7F6F3",
    "surface": "#FFFFFF",
    "border": "#E3E0DA",
    "text": "#1C1B19",
    "text-sub": "#5E5A53",
    "accent": "#1D4F73",
    "on-color": "#FFFFFF",  # 등급 색 · 강조 색 면 위의 글자(= surface 값)
    # 등급 색 4개
    "grade-s": "#1B7A47",
    "grade-a": "#5A7314",
    "grade-b": "#9A5700",
    "grade-c": "#B3261E",
    # 글꼴
    "font": "'Noto Sans KR', sans-serif",
    # 글자 크기 6단계
    "fs-xs": "13px",
    "fs-sm": "14px",
    "fs-md": "16px",
    "fs-lg": "20px",
    "fs-xl": "28px",
    "fs-2xl": "40px",
    "lh-body": "1.6",
    "lh-num": "1.15",
    # 간격 · 모서리 · 그림자
    "sp-1": "4px",
    "sp-2": "8px",
    "sp-3": "12px",
    "sp-4": "16px",
    "sp-6": "24px",
    "sp-8": "32px",
    "sp-12": "48px",
    "radius-sm": "4px",
    "radius-md": "8px",
    "shadow": "none",
}

BASE_DATE = "2026-09-30"
START_LINE = 17  # %
COUNTRY_KO = {
    "ARE": "아랍에미리트", "BRA": "브라질", "CHN": "중국", "DEU": "독일", "EGY": "이집트",
    "GBR": "영국", "IDN": "인도네시아", "IND": "인도", "JPN": "일본", "MEX": "멕시코",
    "MYS": "말레이시아", "NGA": "나이지리아", "NLD": "네덜란드", "POL": "폴란드", "SAU": "사우디아라비아",
    "THA": "태국", "TUR": "튀르키예", "TWN": "대만", "USA": "미국", "VNM": "베트남",
}
FOOTER = "(가상) 합성 데이터 · 기준일 2026-09-30 · 위험 점수는 판단을 돕는 값이고 결정은 사람이 합니다"


def grade_of(pd_bp: int, line_pct: int) -> str:
    """등급 규칙(C부터 검사). 소수 오차를 피하려고 정수로 견줌: pd(만분율) × k ≥ 선(%) × 100."""
    t = line_pct * 100
    if pd_bp >= t:
        return "C"
    if pd_bp * 2 >= t:
        return "B"
    if pd_bp * 4 >= t:
        return "A"
    return "S"


def load() -> pd.DataFrame:
    df = pd.read_csv(SRC, encoding="utf-8-sig")
    unknown = sorted(set(df["country_code"]) - set(COUNTRY_KO))
    if unknown:
        raise SystemExit(f"한글 이름이 없는 나라 코드: {unknown} — COUNTRY_KO에 더해야 함")
    df["pd_bp"] = (df["pd_30d"] * 10000).round().astype(int)
    return df


def records(df: pd.DataFrame) -> list[dict]:
    cols = ["buyer_id", "buyer_name", "country_code", "region", "open_ar_usd", "overdue_usd",
            "pd_30d", "pd_bp", "signal_1"]
    out = []
    for r in df[cols].to_dict("records"):
        out.append({k: (None if pd.isna(v) else (int(v) if k in ("open_ar_usd", "overdue_usd", "pd_bp")
                                                   else v)) for k, v in r.items()})
    return out


def check(df: pd.DataFrame) -> dict:
    g = df["pd_bp"].map(lambda b: grade_of(b, START_LINE))
    counts = {k: int((g == k).sum()) for k in "SABC"}
    c_ar = int(df.loc[g == "C", "open_ar_usd"].sum())
    total = int(df["open_ar_usd"].sum())
    match = int((g == df["grade"]).sum())
    return {"counts": counts, "c_ar": c_ar, "total": total, "match": match, "n": len(df),
            "overdue": int(df["overdue_usd"].sum()), "overdue_n": int((df["overdue_usd"] > 0).sum())}


CSS = """
* { box-sizing: border-box; }
html, body { margin: 0; background: var(--bg); color: var(--text); }
body { font-family: var(--font); font-size: var(--fs-md); line-height: var(--lh-body);
       word-break: keep-all; overflow-wrap: anywhere; }
.wrap { max-width: 1280px; margin: 0 auto; padding: var(--sp-8) var(--sp-12) var(--sp-12); }
.num { font-variant-numeric: tabular-nums; white-space: nowrap; }

/* 머리 */
.head { display: flex; justify-content: space-between; align-items: baseline; gap: var(--sp-4);
        flex-wrap: wrap; padding-bottom: var(--sp-4); border-bottom: 1px solid var(--border); }
.head h1 { margin: 0; font-size: var(--fs-xl); line-height: var(--lh-num); font-weight: 700; color: var(--text); }
.head .date { font-size: var(--fs-sm); color: var(--text-sub); }
.head .scope { flex-basis: 100%; margin: 0; font-size: var(--fs-sm); color: var(--text-sub); }

section { margin-top: var(--sp-8); }
h2 { margin: 0 0 var(--sp-4); font-size: var(--fs-lg); line-height: var(--lh-num); font-weight: 700; color: var(--text); }
.card { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius-md);
        box-shadow: var(--shadow); padding: var(--sp-6); min-width: 0; }

/* KPI */
.kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: var(--sp-4); margin-top: var(--sp-12); }
.kpi .lab { font-size: var(--fs-sm); color: var(--text-sub); }
.kpi .val { display: block; font-size: var(--fs-2xl); line-height: var(--lh-num); font-weight: 700; color: var(--text);
            margin: var(--sp-2) 0; overflow: hidden; }
.kpi .desc { font-size: var(--fs-sm); color: var(--text-sub); }
.kpi.risk .val { color: var(--grade-c); }

/* 등급 분포 + 슬라이더 */
.bar { display: flex; gap: var(--sp-1); height: var(--sp-8); border-radius: var(--radius-sm); overflow: hidden; }
.seg { display: flex; align-items: center; padding-left: var(--sp-2); min-width: var(--sp-1);
       color: var(--on-color); font-size: var(--fs-xs); font-weight: 700; overflow: hidden; }
.chips { display: flex; flex-wrap: wrap; gap: var(--sp-2); margin-top: var(--sp-4); }
.chip { display: inline-flex; align-items: center; gap: var(--sp-2); border: 1px solid var(--border);
        border-radius: var(--radius-sm); padding: var(--sp-1) var(--sp-2); font-size: var(--fs-sm); color: var(--text); }
.tag { display: inline-block; min-width: var(--sp-6); text-align: center; border-radius: var(--radius-sm);
       padding: 0 var(--sp-1); font-size: var(--fs-xs); font-weight: 700; color: var(--on-color); line-height: var(--lh-body); }
.g-S { background: var(--grade-s); } .g-A { background: var(--grade-a); }
.g-B { background: var(--grade-b); } .g-C { background: var(--grade-c); }
.line { display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: var(--sp-4);
        margin-top: var(--sp-6); padding-top: var(--sp-6); border-top: 1px solid var(--border); }
.line label { font-size: var(--fs-sm); color: var(--text-sub); }
.line input { width: 100%; accent-color: var(--accent); margin: 0; }
.line output { font-size: var(--fs-lg); font-weight: 700; color: var(--accent); }
.delta { margin: var(--sp-2) 0 0; font-size: var(--fs-sm); color: var(--text-sub); }
.delta b { color: var(--grade-c); }

/* 위험 상위 10 */
table { width: 100%; border-collapse: collapse; font-size: var(--fs-md); }
th { text-align: left; font-size: var(--fs-sm); font-weight: 700; color: var(--text-sub);
     padding: var(--sp-2) var(--sp-3); border-bottom: 1px solid var(--border); white-space: nowrap; }
td { padding: var(--sp-3); border-bottom: 1px solid var(--border); color: var(--text); vertical-align: top; }
tr:last-child td { border-bottom: 0; }
th.r, td.r { text-align: right; }
td.sig { color: var(--text-sub); font-size: var(--fs-sm); }
.cards { display: none; }
.bc { border-top: 1px solid var(--border); padding: var(--sp-3) 0; }
.bc:first-child { border-top: 0; padding-top: 0; }
.bc .top { display: flex; justify-content: space-between; gap: var(--sp-2); align-items: baseline; }
.bc .name { font-weight: 700; color: var(--text); }
.bc .meta { display: flex; justify-content: space-between; gap: var(--sp-2); font-size: var(--fs-sm); color: var(--text-sub); flex-wrap: wrap; }
.bc .sig { font-size: var(--fs-sm); color: var(--text-sub); }

/* 지역별 채권 */
.reg { display: grid; grid-template-columns: 8em 1fr auto; align-items: center; gap: var(--sp-3); padding: var(--sp-2) 0; }
.reg .rn { font-size: var(--fs-sm); color: var(--text); }
.reg .track { height: var(--sp-4); }
.reg .tot { height: 100%; background: var(--border); border-radius: var(--radius-sm); overflow: hidden; }
.reg .cpart { height: 100%; background: var(--grade-c); }
.reg .amt { text-align: right; font-size: var(--fs-sm); color: var(--text); }
.reg .amt span { display: block; color: var(--text-sub); }
.legend { display: flex; gap: var(--sp-4); flex-wrap: wrap; font-size: var(--fs-sm); color: var(--text-sub); margin-bottom: var(--sp-2); }
.legend i { display: inline-block; width: var(--sp-3); height: var(--sp-3); border-radius: var(--radius-sm); vertical-align: middle; margin-right: var(--sp-1); }

footer { margin-top: var(--sp-8); padding-top: var(--sp-4); border-top: 1px solid var(--border);
         font-size: var(--fs-xs); color: var(--text-sub); }

@media (max-width: 720px) {
  .wrap { padding: var(--sp-6) var(--sp-4) var(--sp-8); }
  .kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--sp-3); margin-top: var(--sp-8); }
  .card { padding: var(--sp-4); }
  .kpi .val { font-size: var(--fs-xl); }
  .line { grid-template-columns: 1fr auto; }
  .line label { grid-column: 1 / -1; }
  .tablewrap { display: none; }
  .cards { display: block; }
  .reg { grid-template-columns: 1fr auto; }
  .reg .track { grid-column: 1 / -1; grid-row: 2; }
}
"""

JS = r"""
(function () {
  var D = JSON.parse(document.getElementById('board-data').textContent);
  var rows = D.rows, START = D.start;
  var $ = function (id) { return document.getElementById(id); };
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) {
    return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function money(v) { return '$' + Math.round(v).toLocaleString('en-US'); }
  function pct(p) { return (p * 100).toFixed(1) + '%'; }
  function signed(n, isMoney) {
    var s = n < 0 ? '−' : '+', a = Math.abs(n);
    return s + (isMoney ? money(a) : a + '곳');
  }
  // 등급 규칙(C부터 검사) — pd(만분율 정수) × k ≥ 선(%) × 100
  function gradeOf(bp, line) { var t = line * 100;
    return bp >= t ? 'C' : bp * 2 >= t ? 'B' : bp * 4 >= t ? 'A' : 'S'; }
  function summary(line) {
    var s = { n: {S:0,A:0,B:0,C:0}, ar: {S:0,A:0,B:0,C:0}, total: 0 };
    rows.forEach(function (r) { var g = gradeOf(r.pd_bp, line); r.g = g;
      s.n[g]++; s.ar[g] += r.open_ar_usd; s.total += r.open_ar_usd; });
    return s;
  }
  var base = summary(START);

  // 숫자가 칸보다 길면 한 단계씩 줄임(fs-2xl → fs-xl → fs-lg).
  // KPI 네 숫자는 같은 크기로 — 가장 긴 숫자가 칸에 들어가는 단계로 맞춤
  var STEPS = ['var(--fs-2xl)', 'var(--fs-xl)', 'var(--fs-lg)'];
  function fit() {
    var els = document.querySelectorAll('.kpi .val');
    var i = window.matchMedia('(max-width: 720px)').matches ? 1 : 0;
    for (; i < STEPS.length; i++) {
      var ok = true;
      els.forEach(function (el) { el.style.fontSize = STEPS[i]; if (el.scrollWidth > el.clientWidth) ok = false; });
      if (ok) break;
    }
  }

  var top10 = rows.slice().sort(function (a, b) { return b.pd_bp - a.pd_bp || (a.buyer_id < b.buyer_id ? -1 : 1); }).slice(0, 10);
  var regions = {};
  rows.forEach(function (r) { regions[r.region] = (regions[r.region] || 0) + r.open_ar_usd; });
  var regOrder = Object.keys(regions).sort(function (a, b) { return regions[b] - regions[a]; });
  var regMax = regions[regOrder[0]];

  function render() {
    var line = +$('line').value, s = summary(line);
    $('lineOut').textContent = line + '%';
    // 2. KPI
    $('k-c-n').textContent = s.n.C + '곳';
    $('k-c-ar').textContent = money(s.ar.C);
    $('k-c-share').textContent = '전체의 ' + (s.ar.C / s.total * 100).toFixed(1) + '%';
    // 3. 등급 분포
    var bar = '', chips = '';
    ['S', 'A', 'B', 'C'].forEach(function (g) {
      if (s.n[g]) bar += '<div class="seg g-' + g + '" style="flex:' + s.n[g] + ' 1 0" title="' + g + ' ' + s.n[g] + '곳">' +
        (s.n[g] / rows.length >= 0.06 ? g + ' ' + s.n[g] : '') + '</div>';
      chips += '<span class="chip"><span class="tag g-' + g + '">' + g + '</span><span class="num">' + s.n[g] +
        '곳 · ' + money(s.ar[g]) + '</span></span>';
    });
    $('gbar').innerHTML = bar; $('gchips').innerHTML = chips;
    $('gbar').setAttribute('aria-label', '등급 분포: ' + ['S','A','B','C'].map(function (g) { return g + ' ' + s.n[g] + '곳'; }).join(', '));
    // 4. 처음 17%와 견준 차이
    $('delta').innerHTML = '처음 ' + START + '%보다 C등급 <b class="num">' + signed(s.n.C - base.n.C) + ' · ' +
      signed(s.ar.C - base.ar.C, true) + '</b>';
    // 5. 위험 상위 10
    var tr = '', cards = '';
    top10.forEach(function (r) {
      var tag = '<span class="tag g-' + r.g + '">' + r.g + '</span>';
      tr += '<tr><td>' + esc(r.buyer_name) + '</td><td>' + esc(r.country) + '</td><td>' + tag + '</td>' +
        '<td class="r num">' + pct(r.pd_30d) + '</td><td class="r num">' + money(r.open_ar_usd) + '</td>' +
        '<td class="r num">' + money(r.overdue_usd) + '</td><td class="sig">' + esc(r.signal_1) + '</td></tr>';
      cards += '<div class="bc"><div class="top"><span class="name">' + esc(r.buyer_name) + '</span><span class="num">' +
        tag + ' ' + pct(r.pd_30d) + '</span></div><div class="meta"><span>' + esc(r.country) + '</span><span class="num">채권 ' +
        money(r.open_ar_usd) + ' · 연체 ' + money(r.overdue_usd) + '</span></div><div class="sig">' + esc(r.signal_1) + '</div></div>';
    });
    $('top-body').innerHTML = tr; $('top-cards').innerHTML = cards;
    // 6. 지역별 채권
    var rg = '';
    regOrder.forEach(function (k) {
      var c = 0; rows.forEach(function (r) { if (r.region === k && r.g === 'C') c += r.open_ar_usd; });
      rg += '<div class="reg"><span class="rn">' + esc(k) + '</span><div class="track"><div class="tot" style="width:' +
        (regions[k] / regMax * 100).toFixed(1) + '%"><div class="cpart" style="width:' + (regions[k] ? c / regions[k] * 100 : 0).toFixed(1) +
        '%"></div></div></div><span class="amt num">' + money(regions[k]) + '<span>C ' + money(c) + '</span></span></div>';
    });
    $('regions').innerHTML = rg;
    fit();
  }
  $('line').addEventListener('input', render);
  window.addEventListener('resize', fit);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(fit);
  render();
})();
"""


def page(df: pd.DataFrame, chk: dict) -> str:
    root = "\n".join(f"  --{k}: {v};" for k, v in TOKENS.items())
    rows = records(df)
    for r in rows:
        r["country"] = COUNTRY_KO[r["country_code"]]
    data = json.dumps({"rows": rows, "start": START_LINE}, ensure_ascii=False, sort_keys=True).replace("</", "<\\/")
    t, c = chk["total"], chk["counts"]
    e = html.escape
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>바이어 리스크 한눈에</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;700&display=swap" rel="stylesheet">
<style>
:root {{
{root}
}}
{CSS}</style></head>
<body><div class="wrap">
<header class="head">
  <h1>바이어 리스크 한눈에</h1>
  <span class="date num">기준일 {BASE_DATE}</span>
  <p class="scope">(가상) 한빛정밀(주) 바이어 {chk['n']}곳 · 합성 데이터</p>
</header>

<div class="kpis">
  <div class="card kpi risk"><div class="lab">위험 바이어</div><span class="val num" id="k-c-n">{c['C']}곳</span><div class="desc">C등급(위험 선 이상)</div></div>
  <div class="card kpi"><div class="lab">C등급 채권</div><span class="val num" id="k-c-ar">${chk['c_ar']:,}</span><div class="desc num" id="k-c-share">전체의 {chk['c_ar'] / t * 100:.1f}%</div></div>
  <div class="card kpi"><div class="lab">전체 채권</div><span class="val num">${t:,}</span><div class="desc num">{chk['n']}곳</div></div>
  <div class="card kpi"><div class="lab">연체 금액</div><span class="val num">${chk['overdue']:,}</span><div class="desc num">연체가 있는 곳 {chk['overdue_n']}곳</div></div>
</div>

<section class="card" aria-labelledby="h-grade">
  <h2 id="h-grade">신호등 등급 분포</h2>
  <div class="bar" id="gbar" role="img"></div>
  <div class="chips" id="gchips"></div>
  <div class="line">
    <label for="line">위험 선(위험 점수가 이 값 이상이면 C등급)</label>
    <input type="range" id="line" min="5" max="30" step="1" value="{START_LINE}">
    <output id="lineOut" class="num" for="line">{START_LINE}%</output>
  </div>
  <p class="delta" id="delta"></p>
</section>

<section aria-labelledby="h-top">
  <h2 id="h-top">위험 상위 10 — 이번 주 전화할 곳</h2>
  <div class="card">
    <div class="tablewrap"><table>
      <thead><tr><th>바이어</th><th>나라</th><th>등급</th><th class="r">위험 점수</th><th class="r">채권</th><th class="r">연체</th><th>위험 신호</th></tr></thead>
      <tbody id="top-body"></tbody>
    </table></div>
    <div class="cards" id="top-cards"></div>
  </div>
</section>

<section aria-labelledby="h-reg">
  <h2 id="h-reg">지역별 채권</h2>
  <div class="card">
    <div class="legend"><span><i style="background:var(--grade-c)"></i>지금 C등급인 몫</span><span><i style="background:var(--border)"></i>그 밖</span></div>
    <div id="regions"></div>
  </div>
</section>

<footer>{e(FOOTER)}</footer>
</div>
<script type="application/json" id="board-data">{data}</script>
<script>{JS}</script>
</body></html>
"""


def main() -> None:
    df = load()
    chk = check(df)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(page(df, chk), encoding="utf-8")
    c = chk["counts"]
    print(f"등급별 곳 수(선 {START_LINE}%): S {c['S']} · A {c['A']} · B {c['B']} · C {c['C']}")
    print(f"C등급 채권 ${chk['c_ar']:,} / 전체 채권 ${chk['total']:,} ({chk['c_ar'] / chk['total'] * 100:.1f}%)")
    print(f"연체 ${chk['overdue']:,} · {chk['overdue_n']}곳")
    print(f"grade 열 일치: {chk['match']}/{chk['n']}")
    print(f"→ {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
