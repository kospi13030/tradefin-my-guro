"""한빛식당(가상) 밥 예보 페이지 — 계산해서 workbench/day3/outputs/hanbit_lunch.html 한 장을 쓴다.

실행: uv run python scripts/lunch_page.py
입력: workbench/day3/outputs/lunch_clean.csv (정제된 표)
      labs/day3/lab-c/nutritionist_memo.md (믿음 글, 읽기만)
출력: workbench/day3/outputs/hanbit_lunch.html (손으로 고치지 않음 — 같은 입력이면 같은 페이지)

지금 구역: 머리 · 영양사님 감 검증
"""

import html
import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "workbench/day3/outputs/lunch_clean.csv"
MEMO = ROOT / "labs/day3/lab-c/nutritionist_memo.md"
OUT = ROOT / "workbench/day3/outputs/hanbit_lunch.html"

LINE = 2.0  # 100명당 2명 — 사람이 정한 '차이 있음' 선

ACCENT = "#0f6e8c"   # 강조 1색
WARN = "#c2410c"     # 경고 1색
GRAY = "#6b7280"


def esc(s) -> str:
    return html.escape(str(s))


def r1(x: float) -> float:
    return round(float(x), 1)


# ------------------------------------------------------------------ 데이터
def load_clean() -> pd.DataFrame:
    df = pd.read_csv(CLEAN, encoding="utf-8-sig", keep_default_na=False)
    df["행사"] = df["행사"].replace("", "없음")
    df["최고기온"] = pd.to_numeric(df["최고기온"], errors="coerce")
    df["per100"] = df["식수"] / df["출근예정"] * 100
    return df


def load_beliefs() -> dict[int, str]:
    """메모의 '제가 믿는 다섯 가지' 글을 그대로 읽는다."""
    out = {}
    for line in MEMO.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^(\d)\.\s+\*\*(.+?)\*\*\s*(.*)$", line.strip())
        if m:
            out[int(m[1])] = (m[2] + " " + m[3]).strip()
    return out


# ------------------------------------------------------------------ 감 검증 계산
def judge(diff: float) -> str:
    """diff = 믿음 방향으로 잰 차이(+면 믿음대로)."""
    if diff >= LINE:
        return "맞음"
    if diff <= -LINE:
        return "틀림"
    return "반만"


def belief_check(df: pd.DataFrame) -> dict:
    base = df[(df["행사"] == "없음") & (df["월급날"] == 0)]
    memo = load_beliefs()
    cards = []

    def two(no, label_a, a, label_b, b, diff, extra=""):
        cards.append({
            "no": no, "memo": memo.get(no, "확인 필요"),
            "bars": [{"label": label_a, "value": r1(a["per100"].mean()), "n": len(a)},
                     {"label": label_b, "value": r1(b["per100"].mean()), "n": len(b)}],
            "diff": r1(diff), "badge": judge(diff), "extra": extra,
        })

    # 믿음 1 비 오는 날 vs 맑은 날 — 비가 더 많아야 믿음대로
    rain, sun = base[base["날씨"] == "비"], base[base["날씨"] == "맑음"]
    two(1, "비 오는 날", rain, "맑은 날", sun, rain["per100"].mean() - sun["per100"].mean())

    # 믿음 2 금요일 vs 월–목 — 금요일이 적어야 믿음대로
    fri, mt = base[base["요일"] == "금"], base[base["요일"].isin(["월", "화", "수", "목"])]
    two(2, "금요일", fri, "월–목", mt, mt["per100"].mean() - fri["per100"].mean())

    # 믿음 3 메뉴별(높은 순) — 돈가스가 1등이고 2등보다 2명 이상
    menu = (base.groupby("메인메뉴")["per100"].agg(["mean", "count"])
            .sort_values("mean", ascending=False))
    ranks = list(menu.index)
    top, top_v = ranks[0], menu["mean"].iloc[0]
    don_v = menu.loc["돈가스", "mean"] if "돈가스" in menu.index else float("nan")
    if top == "돈가스":
        gap = top_v - menu["mean"].iloc[1]
        badge = "맞음" if gap >= LINE else "반만"
        rival = ranks[1]
    else:
        gap = don_v - top_v  # 음수
        badge = "반만" if abs(gap) < LINE else "틀림"
        rival = top
    cards.append({
        "no": 3, "memo": memo.get(3, "확인 필요"),
        "bars": [{"label": m, "value": r1(menu.loc[m, "mean"]), "n": int(menu.loc[m, "count"]),
                  "hl": m == "돈가스"} for m in ranks],
        "compare": {"돈가스": r1(don_v), rival: r1(menu.loc[rival, "mean"])},
        "rank": ranks.index("돈가스") + 1 if "돈가스" in ranks else None,
        "top": top, "diff": r1(gap), "badge": badge, "extra": "",
    })

    # 믿음 4 31도 이상 vs 25도 이상 31도 미만 — 더운 날이 적어야 믿음대로
    hot = base[base["최고기온"] >= 31]
    warm = base[(base["최고기온"] >= 25) & (base["최고기온"] < 31)]
    two(4, "31도 이상", hot, "25–31도", warm, warm["per100"].mean() - hot["per100"].mean(),
        extra=f"31도 이상인 날 {len(hot)}일")

    # 믿음 5 월요일 vs 화–목 — 월요일이 적어야 믿음대로
    mon, tt = base[base["요일"] == "월"], base[base["요일"].isin(["화", "수", "목"])]
    two(5, "월요일", mon, "화–목", tt, tt["per100"].mean() - mon["per100"].mean())

    # 메모에 없던 규칙: 월급날(모두) vs 보통 날
    pay = df[df["월급날"] == 1]
    d = pay["per100"].mean() - base["per100"].mean()
    cards.append({
        "no": 0, "memo": "메모에 없던 규칙 — 월급날",
        "bars": [{"label": "월급날", "value": r1(pay["per100"].mean()), "n": len(pay)},
                 {"label": "보통 날", "value": r1(base["per100"].mean()), "n": len(base)}],
        "diff": r1(d), "badge": "메모에 없음",
        "extra": ("월급날이 보통 날보다 " + ("적음" if d < 0 else "많음")
                  + (" — 차이 있음" if abs(d) >= LINE else " — 차이 2명 안쪽")),
    })
    return {"base_days": len(base), "cards": cards}


# ------------------------------------------------------------------ 화면
CSS = f"""
:root {{ --bg:#f5f6f8; --card:#ffffff; --ink:#1f2937; --sub:{GRAY}; --line:#e5e7eb;
        --accent:{ACCENT}; --warn:{WARN}; }}
* {{ box-sizing:border-box; }}
html,body {{ margin:0; background:var(--bg); color:var(--ink); }}
body {{ font-family:'Noto Sans KR',sans-serif; font-size:16px; line-height:1.6;
        word-break:keep-all; overflow-wrap:anywhere; }}
.wrap {{ max-width:1040px; margin:0 auto; padding:24px 16px 48px; }}
header h1 {{ font-size:28px; margin:0 0 4px; }}
header p {{ margin:0; color:var(--sub); font-size:15px; }}
section {{ margin-top:32px; }}
section > h2 {{ font-size:21px; margin:0 0 4px; }}
section > .lead {{ margin:0 0 16px; color:var(--sub); font-size:15px; }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(300px,1fr)); gap:16px; }}
.card {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:16px; min-width:0; }}
.card .top {{ display:flex; justify-content:space-between; align-items:flex-start; gap:8px; }}
.card .no {{ font-size:14px; color:var(--sub); }}
.card .memo {{ font-weight:700; margin:2px 0 12px; }}
.badge {{ flex:none; font-size:14px; font-weight:700; padding:2px 10px; border-radius:999px; color:#fff; }}
.b-맞음 {{ background:var(--accent); }} .b-반만 {{ background:{GRAY}; }} .b-틀림 {{ background:var(--warn); }}
.b-메모에없음 {{ background:#fff; color:var(--ink); border:1px solid var(--ink); }}
.nums {{ display:flex; gap:16px; flex-wrap:wrap; margin-bottom:10px; }}
.nums div {{ min-width:0; }}
.nums b {{ font-size:24px; }}
.nums span {{ display:block; font-size:14px; color:var(--sub); }}
.bar {{ display:grid; grid-template-columns:5.5em 1fr 3em; align-items:center; gap:8px; font-size:14px; margin:4px 0; }}
.bar .track {{ background:#eef0f3; height:12px; border-radius:6px; overflow:hidden; }}
.bar .fill {{ height:100%; background:#9ca3af; }}
.bar.hl .fill {{ background:var(--accent); }}
.bar .v {{ text-align:right; font-variant-numeric:tabular-nums; }}
.note {{ font-size:14px; color:var(--sub); margin-top:8px; }}
.card.extra {{ border-style:dashed; }}
"""


def bars_html(bars, hl_first=True):
    vmax = max(b["value"] for b in bars) or 1
    out = []
    for i, b in enumerate(bars):
        hl = b.get("hl", hl_first and i == 0)
        w = b["value"] / vmax * 100
        out.append(
            f'<div class="bar{" hl" if hl else ""}"><span>{esc(b["label"])}</span>'
            f'<div class="track"><div class="fill" style="width:{w:.1f}%"></div></div>'
            f'<span class="v">{b["value"]:.1f}</span></div>')
    return "".join(out)


def card_html(c):
    badge_cls = "b-" + c["badge"].replace(" ", "")
    title = f"믿음 {c['no']}" if c["no"] else "메모에 없던 규칙"
    if c["no"] == 3:
        (n1, v1), (n2, v2) = list(c["compare"].items())
        nums = (f'<div><b>{v1:.1f}</b><span>{esc(n1)} ({c["rank"]}등)</span></div>'
                f'<div><b>{v2:.1f}</b><span>{esc(n2)}{" (1등)" if c["top"] == n2 else " (2등)"}</span></div>')
        note = (f'돈가스가 1등, 2등보다 {c["diff"]:.1f}명 많음' if c["top"] == "돈가스"
                else f'1등은 {esc(c["top"])} — 돈가스는 {c["rank"]}등, 1등보다 {abs(c["diff"]):.1f}명 적음')
    else:
        a, b = c["bars"]
        nums = (f'<div><b>{a["value"]:.1f}</b><span>{esc(a["label"])} · {a["n"]}일</span></div>'
                f'<div><b>{b["value"]:.1f}</b><span>{esc(b["label"])} · {b["n"]}일</span></div>')
        note = c["extra"] or (f'믿음 쪽으로 {c["diff"]:+.1f}명' if c["no"] else "")
        if c["no"] and c["extra"]:
            note = f'믿음 쪽으로 {c["diff"]:+.1f}명 · {c["extra"]}'
    return (f'<article class="card{" extra" if not c["no"] else ""}">'
            f'<div class="top"><div><div class="no">{title}</div>'
            f'<div class="memo">{esc(c["memo"])}</div></div>'
            f'<span class="badge {badge_cls}">{esc(c["badge"])}</span></div>'
            f'<div class="nums">{nums}</div>{bars_html(c["bars"], hl_first=c["no"] != 3)}'
            f'<div class="note">{note}</div></article>')


def section_beliefs(bc: dict) -> str:
    cards = "".join(card_html(c) for c in bc["cards"])
    return (f'<section id="beliefs"><h2>영양사님 감 검증</h2>'
            f'<p class="lead">출근 100명당 식수로 견줌(식수 ÷ 출근예정 × 100). 행사 없고 월급날 아닌 날 '
            f'{bc["base_days"]}일 기준. 100명당 2명 이상 차이 나면 \'차이 있음\'.</p>'
            f'<div class="grid">{cards}</div></section>')


def header_html(df: pd.DataFrame) -> str:
    return (f'<header><h1>한빛식당 밥 예보</h1>'
            f'<p>(가상) 한빛정밀(주) 본사 구내식당 · 기록 {df["날짜"].min()} – {df["날짜"].max()} · '
            f'만든 사람 총무팀 최 대리(가상)</p></header>')


def page(df: pd.DataFrame, sections: list[str], data: dict) -> str:
    payload = json.dumps(data, ensure_ascii=False, sort_keys=True).replace("</", "<\\/")
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>한빛식당 밥 예보</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;700&display=swap" rel="stylesheet">
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<style>{CSS}</style></head>
<body><div class="wrap">
{header_html(df)}
{''.join(sections)}
</div>
<script type="application/json" id="page-data">{payload}</script>
</body></html>
"""


def main() -> None:
    df = load_clean()
    bc = belief_check(df)
    sections = [section_beliefs(bc)]
    OUT.write_text(page(df, sections, {"beliefs": bc}), encoding="utf-8")

    print(f"감 검증 기준 날 {bc['base_days']}일")
    for c in bc["cards"]:
        if c["no"] == 3:
            print(f"  믿음 3: {c['compare']} · 1등 {c['top']} · 돈가스 {c['rank']}등 · 차이 {c['diff']} → {c['badge']}")
            print("     메뉴 순위:", ", ".join(f"{b['label']} {b['value']}({b['n']}일)" for b in c["bars"]))
        else:
            a, b = c["bars"]
            print(f"  {'믿음 ' + str(c['no']) if c['no'] else '월급날'}: {a['label']} {a['value']}({a['n']}일)"
                  f" vs {b['label']} {b['value']}({b['n']}일) · 차이 {c['diff']} → {c['badge']} {c['extra']}")
    print(f"→ {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
