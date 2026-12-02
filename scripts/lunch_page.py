"""한빛식당(가상) 밥 예보 페이지 — 계산해서 workbench/day3/outputs/hanbit_lunch.html 한 장을 쓴다.

실행: uv run python scripts/lunch_page.py
입력: workbench/day3/outputs/lunch_clean.csv (정제된 표)
      labs/day3/lab-c/nutritionist_memo.md (믿음 글, 읽기만)
출력: workbench/day3/outputs/hanbit_lunch.html (손으로 고치지 않음 — 같은 입력이면 같은 페이지)

      labs/day3/lab-c/next_week_plan.csv (다음 주 계획, 읽기만)
지금 구역: 머리 · 다음 주 예보 · 예보 성적표 · 영양사님 감 검증
"""

import html
import json
import math
import re
from pathlib import Path

import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.linear_model import LinearRegression

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "workbench/day3/outputs/lunch_clean.csv"
MEMO = ROOT / "labs/day3/lab-c/nutritionist_memo.md"
PLAN = ROOT / "labs/day3/lab-c/next_week_plan.csv"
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


# ------------------------------------------------------------------ 예보관 시험 계산
TEST_START = "2026-09-14"
CAT_COLS = ["요일", "날씨", "메인메뉴", "행사"]
NUM_COLS = ["최고기온", "월급날", "출근예정"]
COST = 4500  # 1인분 원가(가정)
MARGIN = 10  # AI 준비 여유분
MENU_MULT = {"돈가스": 1.1, "카레": 1.1, "샐러드": 0.9}
EVENTS = {"2026-09-23": "추석 연휴 전날 · 돈가스", "2026-09-30": "비 오는 수요일 · 카레"}


def half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


def make_features(rows: pd.DataFrame, temp_fill: float, columns=None) -> pd.DataFrame:
    """재료 열 만들기 — 배울 때 만든 열(columns)에 맞추고 없는 열은 0."""
    x = rows[CAT_COLS + NUM_COLS].copy()
    x["최고기온"] = pd.to_numeric(x["최고기온"], errors="coerce").fillna(temp_fill)
    x["행사"] = x["행사"].replace("", "없음")
    x = pd.get_dummies(x, columns=CAT_COLS, dtype=int)  # drop_first 없이
    if columns is not None:
        x = x.reindex(columns=columns, fill_value=0)
    return x.astype(float)


def formula(df: pd.DataFrame, day: str, weekday: str, menu: str) -> float:
    """영양사님 공식: 그날 전 같은 요일 실제 식수 4개(가까운 날부터) 평균 × 메뉴 배수."""
    prev = df[(df["날짜"] < day) & (df["요일"] == weekday)].sort_values("날짜").tail(4)
    if len(prev) < 4:
        raise ValueError(f"{day}: 같은 요일 앞 기록이 4개보다 적음 — 확인 필요")
    return prev["식수"].mean() * MENU_MULT.get(menu, 1.0)


def fit_forecasters(df: pd.DataFrame) -> dict:
    train = df[df["날짜"] < TEST_START]
    test = df[df["날짜"] >= TEST_START].sort_values("날짜")
    temp_fill = float(train["최고기온"].median())
    x_tr = make_features(train, temp_fill)
    cols = list(x_tr.columns)
    x_te = make_features(test, temp_fill, cols)
    y_tr, y_te = train["식수"].astype(float), test["식수"].astype(float)

    models = {
        "선형 회귀": LinearRegression(),
        "LightGBM": LGBMRegressor(n_estimators=300, learning_rate=0.05, num_leaves=15,
                                  min_child_samples=5, random_state=42, verbose=-1),
    }
    preds, mae = {}, {}
    for name, m in models.items():
        m.fit(x_tr, y_tr)
        preds[name] = m.predict(x_te)
        mae[name] = float((abs(preds[name] - y_te.values)).mean())
    pick = min(mae, key=mae.get)
    return {"train": train, "test": test, "cols": cols, "temp_fill": temp_fill,
            "models": models, "preds": preds, "mae": mae, "pick": pick}


def scorecard(df: pd.DataFrame, fc: dict) -> dict:
    test = fc["test"]
    days = []
    for (_, r), p in zip(test.iterrows(), fc["preds"][fc["pick"]]):
        f = formula(df, r["날짜"], r["요일"], r["메인메뉴"])
        ai_prep = half_up(p) + MARGIN
        f_prep = half_up(f)
        a = int(r["식수"])
        days.append({
            "date": r["날짜"], "weekday": r["요일"], "menu": r["메인메뉴"], "actual": a,
            "ai": round(float(p), 1), "ai_prep": ai_prep,
            "formula": round(f, 1), "f_prep": f_prep,
            "ai_left": max(ai_prep - a, 0), "ai_short": max(a - ai_prep, 0),
            "f_left": max(f_prep - a, 0), "f_short": max(a - f_prep, 0),
        })

    def tot(k):
        return int(sum(d[k] for d in days))

    summary = {
        "ai": {"mae": round(fc["mae"][fc["pick"]], 1),
               "left": tot("ai_left"), "left_won": tot("ai_left") * COST,
               "short": tot("ai_short"), "short_days": sum(d["ai_short"] > 0 for d in days)},
        "formula": {"mae": round(sum(abs(d["formula"] - d["actual"]) for d in days) / len(days), 1),
                    "left": tot("f_left"), "left_won": tot("f_left") * COST,
                    "short": tot("f_short"), "short_days": sum(d["f_short"] > 0 for d in days)},
    }
    return {"n_test": len(days), "n_train": len(fc["train"]),
            "mae": {k: round(v, 1) for k, v in fc["mae"].items()}, "pick": fc["pick"],
            "days": days, "summary": summary, "events": EVENTS}


# ------------------------------------------------------------------ 다음 주 예보 계산
def comment_for(r: dict, bc: dict) -> str:
    """영양사님께 드리는 한 줄 — 그날 조건 + 공식과의 차이. 숫자는 계산값만."""
    facts = {c["no"]: c for c in bc["cards"]}
    conds = [f'{r["weekday"]}요일']
    if r["weather"] != "맑음":
        conds.append(f'{r["weather"]} 예보')
    conds.append(f'{r["menu"]}')
    if r["event"] != "없음":
        conds.append(r["event"])
    if r["payday"]:
        conds.append("월급날")
    why = ""  # 감 검증 카드의 차이(diff)를 그대로 씀
    if r["payday"]:
        why = f' 지난 기록에서 월급날은 출근 100명당 {abs(facts[0]["diff"]):.1f}명 적게 오셨어요.'
    elif r["weather"] == "비":
        why = f' 지난 기록에서 비 오는 날은 출근 100명당 {facts[1]["diff"]:.1f}명 더 오셨어요.'
    elif r["weekday"] == "금":
        why = f' 지난 기록에서 금요일은 출근 100명당 {facts[2]["diff"]:.1f}명 적게 오셨어요.'
    gap = r["forecast"] - r["formula"]
    if gap == 0:
        vs = "영양사님 공식과 같은 숫자예요."
    else:
        vs = f'영양사님 공식보다 {abs(gap)}명 {"많게" if gap > 0 else "적게"} 봤어요.'
    last = conds[-1][-1]
    has_final = "가" <= last <= "힣" and (ord(last) - 0xAC00) % 28 != 0
    return f'{" · ".join(conds)}{"이에요" if has_final else "예요"}. {vs}{why}'


def next_week(df: pd.DataFrame, fc: dict, bc: dict) -> dict:
    plan = pd.read_csv(PLAN, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    q = plan.rename(columns={"날씨예보": "날씨", "최고기온예보": "최고기온"}).copy()
    q["월급날"] = (q["월급날"].str.strip() == "Y").astype(int)
    q["행사"] = q["행사"].replace("", "없음")
    q["출근예정"] = q["출근예정"].astype(float)
    x = make_features(q, fc["temp_fill"], fc["cols"])
    preds = fc["models"][fc["pick"]].predict(x)

    days = []
    for (_, r), p in zip(q.iterrows(), preds):
        fv = formula(df, r["날짜"], r["요일"], r["메인메뉴"])
        d = {"date": r["날짜"], "weekday": r["요일"], "menu": r["메인메뉴"], "weather": r["날씨"],
             "temp": r["최고기온"], "event": r["행사"], "payday": int(r["월급날"]),
             "attend": int(r["출근예정"]), "raw": round(float(p), 1), "forecast": half_up(p),
             "formula": half_up(fv)}
        d["prep"] = d["forecast"] + MARGIN
        days.append(d)
    hi = max(days, key=lambda d: d["forecast"])["date"]
    lo = min(days, key=lambda d: d["forecast"])["date"]
    for d in days:
        d["mark"] = "이번 주 가장 많음" if d["date"] == hi else ("이번 주 가장 적음" if d["date"] == lo else "")
        d["comment"] = comment_for(d, bc)
    return {"days": days, "hi": hi, "lo": lo, "pick": fc["pick"]}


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
.duel {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:16px; margin-bottom:16px; }}
.duel .card {{ text-align:left; }}
.duel .card.win {{ border:2px solid var(--accent); }}
.big {{ font-size:32px; font-weight:700; line-height:1.2; font-variant-numeric:tabular-nums; }}
.pick {{ display:inline-block; font-size:14px; font-weight:700; color:#fff; background:var(--accent);
         border-radius:999px; padding:2px 10px; margin-left:6px; vertical-align:middle; }}
.motto {{ font-weight:700; margin:0 0 16px; }}
.chartbox {{ position:relative; height:300px; width:100%; }}
.marks {{ margin:10px 0 0; padding-left:18px; font-size:14px; }}
.marks li {{ margin:2px 0; }}
.vs {{ display:grid; grid-template-columns:1fr 1fr; gap:8px; }}
.vs > div {{ min-width:0; }}
.vs .who {{ font-size:14px; color:var(--sub); }}
.vs .val {{ font-size:24px; font-weight:700; font-variant-numeric:tabular-nums; }}
.vs .ai .val {{ color:var(--accent); }}
.vs .sub {{ font-size:14px; color:var(--sub); }}
.card h3 {{ font-size:16px; margin:0 0 8px; }}
.legend {{ display:flex; flex-wrap:wrap; gap:12px; font-size:14px; margin-bottom:6px; }}
.legend i {{ display:inline-block; width:18px; height:3px; vertical-align:middle; margin-right:4px; }}
.week {{ display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:12px; }}
@media (max-width:760px) {{ .week {{ grid-template-columns:1fr; }} }}
.day {{ background:var(--card); border:1px solid var(--line); border-radius:16px; padding:16px; min-width:0;
        display:flex; flex-direction:column; gap:6px; }}
.day.hi {{ border:2px solid var(--accent); }}
.day.lo {{ border:2px solid var(--warn); }}
.day .when {{ font-size:15px; color:var(--sub); }}
.day .when b {{ color:var(--ink); font-size:18px; margin-right:4px; }}
.day .mark {{ align-self:flex-start; font-size:14px; font-weight:700; color:#fff; border-radius:999px; padding:1px 10px; }}
.day.hi .mark {{ background:var(--accent); }} .day.lo .mark {{ background:var(--warn); }}
.day .num {{ font-size:40px; font-weight:700; line-height:1.1; font-variant-numeric:tabular-nums; }}
.day .num small {{ font-size:20px; margin-left:2px; }}
.day .prep {{ font-size:18px; font-weight:700; color:var(--accent); }}
.day .fx {{ font-size:14px; color:var(--sub); }}
.tags {{ display:flex; flex-wrap:wrap; gap:4px; margin:4px 0; }}
.tag {{ font-size:14px; border:1px solid var(--line); background:#f9fafb; border-radius:6px; padding:0 8px; }}
.tag.pay {{ border-color:var(--warn); color:var(--warn); }}
.day .cm {{ font-size:14px; line-height:1.55; border-top:1px solid var(--line); padding-top:8px; margin-top:auto; }}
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


def section_next_week(nw: dict) -> str:
    cards = ""
    for d in nw["days"]:
        cls = " hi" if d["date"] == nw["hi"] else (" lo" if d["date"] == nw["lo"] else "")
        tags = [f'<span class="tag">{esc(d["weather"])} · {esc(d["temp"])}도</span>',
                f'<span class="tag">{esc(d["menu"])}</span>']
        if d["event"] != "없음":
            tags.append(f'<span class="tag">{esc(d["event"])}</span>')
        if d["payday"]:
            tags.append('<span class="tag pay">월급날</span>')
        mark = f'<span class="mark">{esc(d["mark"])}</span>' if d["mark"] else ""
        cards += (f'<article class="day{cls}">'
                  f'<div class="when"><b>{d["date"][5:].replace("-", "/")}</b>{esc(d["weekday"])}요일</div>{mark}'
                  f'<div class="num">{d["forecast"]}<small>명</small></div>'
                  f'<div class="prep">준비 {d["prep"]}인분</div>'
                  f'<div class="fx">영양사님 공식이면 {d["formula"]}인분</div>'
                  f'<div class="tags">{"".join(tags)}</div>'
                  f'<div class="cm">{esc(d["comment"])}</div></article>')
    first, last = nw["days"][0]["date"], nw["days"][-1]["date"]
    return (f'<section id="next-week"><h2>다음 주 예보</h2>'
            f'<p class="lead">{first[5:].replace("-", "/")}–{last[5:].replace("-", "/")} · '
            f'우리 예보관({esc(nw["pick"])})이 본 점심 인원. 준비 = 예보 + {MARGIN}인분. '
            f'준비량은 영양사님이 정함.</p>'
            f'<div class="week">{cards}</div></section>')


def section_scorecard(sc: dict) -> str:
    pick = sc["pick"]
    duel = ""
    for name, v in sc["mae"].items():
        win = name == pick
        duel += (f'<div class="card{" win" if win else ""}"><div class="no">예보관 · {esc(name)}'
                 f'{"<span class=pick>우리 예보관</span>" if win else ""}</div>'
                 f'<div class="big">{v:.1f}인분</div>'
                 f'<div class="note">시험 {sc["n_test"]}일 동안 하루 평균 이만큼 차이 남</div></div>')

    ev_lines = ""
    by_date = {d["date"]: d for d in sc["days"]}
    for day, label in sc["events"].items():
        d = by_date.get(day)
        if d:
            ev_lines += (f'<li><b>{day[5:].replace("-", "/")}</b> {esc(label)} — 실제 {d["actual"]}명 · '
                         f'우리 예보관 {d["ai"]:.0f}명 · 영양사님 공식 {d["f_prep"]}인분</li>')

    s_ai, s_f = sc["summary"]["ai"], sc["summary"]["formula"]

    def vs(title, ai_val, ai_sub, f_val, f_sub):
        return (f'<div class="card"><h3>{title}</h3><div class="vs">'
                f'<div class="ai"><div class="who">AI(+{MARGIN}인분)</div><div class="val">{ai_val}</div>'
                f'<div class="sub">{ai_sub}</div></div>'
                f'<div><div class="who">영양사님 공식</div><div class="val">{f_val}</div>'
                f'<div class="sub">{f_sub}</div></div></div></div>')

    cards = (
        vs("하루 평균 몇 인분 차이", f'{s_ai["mae"]:.1f}', "인분", f'{s_f["mae"]:.1f}', "인분")
        + vs("남은 밥(20일 합계)", f'{s_ai["left"]:,}인분', f'{s_ai["left_won"]:,}원',
             f'{s_f["left"]:,}인분', f'{s_f["left_won"]:,}원')
        + vs("모자란 밥 = 컵라면을 드신 분", f'{s_ai["short"]:,}인분', f'모자란 날 {s_ai["short_days"]}일',
             f'{s_f["short"]:,}인분', f'모자란 날 {s_f["short_days"]}일')
    )
    return (f'<section id="scorecard"><h2>예보 성적표</h2>'
            f'<p class="lead">{TEST_START} 전 {sc["n_train"]}일로 배우고, 그 뒤 {sc["n_test"]}일로 시험함'
            f'(시험 기간은 배울 때 쓰지 않음). 예보관 설정은 모두 같은 결과를 보려고 고정.</p>'
            f'<div class="duel">{duel}</div>'
            f'<p class="motto">복잡한 쪽이 늘 이기지는 않는다 — 시험으로 고른다</p>'
            f'<div class="card"><h3>시험 {sc["n_test"]}일 — 실제와 예보</h3>'
            f'<div class="legend"><span><i style="background:#1f2937"></i>실제</span>'
            f'<span><i style="background:{ACCENT}"></i>우리 예보관({esc(pick)})</span>'
            f'<span><i style="background:{WARN}"></i>영양사님 공식</span></div>'
            f'<div class="chartbox"><canvas id="testChart" aria-label="시험 기간 실제와 예보 선 그래프"></canvas></div>'
            f'<ul class="marks">{ev_lines}</ul></div>'
            f'<div class="duel" style="margin-top:16px">{cards}</div>'
            f'<p class="note">AI 준비 = 우리 예보관 예보(반올림) + {MARGIN}인분 · 영양사님 준비 = 공식(반올림) · '
            f'1인분 원가 {COST:,}원(가정)</p></section>')


CHART_JS = f"""
(function() {{
  var data = JSON.parse(document.getElementById('page-data').textContent);
  var sc = data.scorecard; if (!sc) return;
  var el = document.getElementById('testChart');
  if (typeof Chart === 'undefined') {{
    el.parentNode.innerHTML = '<p class="note">그래프를 불러오지 못함(인터넷 연결 확인) — 아래 숫자 카드는 그대로 볼 수 있음</p>';
    return;
  }}
  var labels = sc.days.map(function(d) {{ return d.date.slice(5).replace('-', '/') + '(' + d.weekday + ')'; }});
  var isEv = sc.days.map(function(d) {{ return !!sc.events[d.date]; }});
  var r = function(base, big) {{ return isEv.map(function(e) {{ return e ? big : base; }}); }};
  new Chart(el, {{
    type: 'line',
    data: {{ labels: labels, datasets: [
      {{ label: '실제', data: sc.days.map(function(d) {{ return d.actual; }}), borderColor: '#1f2937',
         backgroundColor: '#1f2937', pointRadius: r(2, 7), borderWidth: 2, tension: 0 }},
      {{ label: '우리 예보관', data: sc.days.map(function(d) {{ return Math.round(d.ai); }}), borderColor: '{ACCENT}',
         backgroundColor: '{ACCENT}', pointRadius: r(2, 5), borderWidth: 2, tension: 0 }},
      {{ label: '영양사님 공식', data: sc.days.map(function(d) {{ return d.f_prep; }}), borderColor: '{WARN}',
         backgroundColor: '{WARN}', pointRadius: r(2, 5), borderWidth: 2, borderDash: [5, 4], tension: 0 }}
    ]}},
    options: {{ responsive: true, maintainAspectRatio: false, interaction: {{ mode: 'index', intersect: false }},
      plugins: {{ legend: {{ display: false }},
        tooltip: {{ callbacks: {{ afterTitle: function(items) {{
          var d = sc.days[items[0].dataIndex]; return (sc.events[d.date] || d.menu); }} }} }} }},
      scales: {{ x: {{ ticks: {{ font: {{ size: 12 }}, maxRotation: 60, autoSkip: true }} }},
                 y: {{ ticks: {{ font: {{ size: 12 }} }}, title: {{ display: true, text: '명 · 인분' }} }} }} }}
  }});
}})();
"""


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
<script>{CHART_JS}</script>
</body></html>
"""


def main() -> None:
    df = load_clean()
    bc = belief_check(df)
    fc = fit_forecasters(df)
    sc = scorecard(df, fc)
    nw = next_week(df, fc, bc)
    # 구역 순서: 머리 → 다음 주 예보 → 예보 성적표 → 영양사님 감 검증
    sections = [section_next_week(nw), section_scorecard(sc), section_beliefs(bc)]
    OUT.write_text(page(df, sections, {"beliefs": bc, "scorecard": sc, "next_week": nw}),
                   encoding="utf-8")

    print("다음 주 예보:")
    for d in nw["days"]:
        print(f"  {d['date']}({d['weekday']}) 예보 {d['forecast']}명(원값 {d['raw']}) · 준비 {d['prep']}인분"
              f" · 공식 {d['formula']}인분 {d['mark']}")
        print(f"     {d['comment']}")

    print(f"배우는 기간 {sc['n_train']}일 · 시험 기간 {sc['n_test']}일 · 재료 열 {len(fc['cols'])}개"
          f" · 기온 빈칸 채움값 {fc['temp_fill']}")
    print("시험 성적(하루 평균 몇 인분 차이):", sc["mae"], "→ 우리 예보관:", sc["pick"])
    for d in sc["days"]:
        if d["date"] in EVENTS:
            print(f"  {d['date']} 실제 {d['actual']} · AI 예보 {d['ai']} (준비 {d['ai_prep']}) · 공식 {d['formula']} (준비 {d['f_prep']})")
    for k, s in sc["summary"].items():
        print(f"  {k}: {s}")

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
