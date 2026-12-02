"""한빛식당(가상) — 정해진 믿음 5개 · 월급날 말고 다른 규칙 후보를 찾는다.

실행: uv run python scripts/lunch_explore.py
입력: workbench/day3/outputs/lunch_clean.csv
출력: workbench/day3/outputs/lunch_more_rules.md

잣대(감 검증과 같음): 출근 100명당 식수(식수 ÷ 출근예정 × 100)로 견주고, 2명 이상이면 '차이 있음'.
유효 판정: ① 전체 차이 2명 이상 ② 기록을 앞뒤 반으로 나눠 두 기간 모두 같은 방향으로 2명 이상
           ③ 해당 날이 전체 8일 이상. 셋 다 맞으면 '유효', ①만 맞으면 '후보', 아니면 '차이 작음'.
"""

from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "workbench/day3/outputs/lunch_clean.csv"
OUT = ROOT / "workbench/day3/outputs/lunch_more_rules.md"
LINE, MIN_N = 2.0, 8


def load() -> pd.DataFrame:
    df = pd.read_csv(CLEAN, encoding="utf-8-sig", keep_default_na=False)
    df["행사"] = df["행사"].replace("", "없음")
    df["최고기온"] = pd.to_numeric(df["최고기온"], errors="coerce")
    df["per100"] = df["식수"] / df["출근예정"] * 100
    df["d"] = pd.to_datetime(df["날짜"])
    # 앞 영업일과의 간격(정제 뒤 표 기준). 3일 넘게 비면 그 사이 휴무 · 연휴가 있었던 것
    gap_prev = df["d"].diff().dt.days
    gap_next = (-df["d"].diff(-1)).dt.days
    wd = df["d"].dt.weekday
    df["연휴 뒤 첫날"] = ((gap_prev > 1) & ~((wd == 0) & (gap_prev == 3))).fillna(False)
    df["연휴 전 마지막 날"] = ((gap_next > 1) & ~((wd == 4) & (gap_next == 3))).fillna(False)
    # 원본에서 휴무(공휴일)로 빠진 날 앞뒤를 잡기 위해, 표에 없는 평일도 '쉬는 날'로 봄
    #  (단, 정제에서 식수 빈칸 · 불가능한 식수로 빠진 날도 '없는 날'이 되므로 아래 주의 참고)
    mid = df["d"].iloc[len(df) // 2]
    df["기간"] = (df["d"] < mid).map({True: "앞", False: "뒤"})
    df["달"] = df["d"].dt.month
    return df


def compare(df, name, a_mask, b_mask, label_a, label_b, belief=""):
    a, b = df[a_mask], df[b_mask]
    if len(a) == 0 or len(b) == 0:
        return None
    diff = a["per100"].mean() - b["per100"].mean()
    halves = {}
    for h in ["앞", "뒤"]:
        ah, bh = a[a["기간"] == h], b[b["기간"] == h]
        halves[h] = (ah["per100"].mean() - bh["per100"].mean()) if len(ah) and len(bh) else float("nan")
    same = all(pd.notna(v) and abs(v) >= LINE and (v > 0) == (diff > 0) for v in halves.values())
    if abs(diff) >= LINE and same and len(a) >= MIN_N:
        verdict = "유효"
    elif abs(diff) >= LINE:
        verdict = "후보"
    else:
        verdict = "차이 작음"
    return {"규칙": name, "A": f"{label_a} {a['per100'].mean():.1f}({len(a)}일)",
            "B": f"{label_b} {b['per100'].mean():.1f}({len(b)}일)", "차이": round(diff, 1),
            "앞 반": round(halves["앞"], 1), "뒤 반": round(halves["뒤"], 1),
            "판정": verdict, "메모": belief}


def main() -> None:
    df = load()
    plain = (df["행사"] == "없음") & (df["월급날"] == 0)
    base = df[plain]
    rows = []

    def add(*args, **kw):
        r = compare(*args, **kw)
        if r:
            rows.append(r)

    # 1) 행사별 — 행사 날 vs 보통 날(행사 없고 월급날 아님)
    for ev in sorted(df.loc[df["행사"] != "없음", "행사"].unique()):
        add(df, f"행사: {ev}", (df["행사"] == ev), plain, ev, "보통 날")

    # 2) 날씨 나머지 — 흐림 · 눈 · 모름 vs 맑음 (보통 날만)
    for w in ["흐림", "눈", "모름"]:
        add(base, f"날씨: {w}", base["날씨"] == w, base["날씨"] == "맑음", w, "맑음")

    # 3) 추운 날 — 5도 미만 vs 15–25도
    t = base["최고기온"]
    add(base, "기온: 5도 미만(추운 날)", t < 5, (t >= 15) & (t < 25), "5도 미만", "15–25도")

    # 4) 요일별 — 각 요일 vs 나머지 평일
    for w in ["화", "수", "목"]:
        add(base, f"요일: {w}요일", base["요일"] == w, base["요일"] != w, f"{w}요일", "다른 요일")

    # 5) 연휴 앞뒤
    add(base, "연휴 전 마지막 날", base["연휴 전 마지막 날"], ~base["연휴 전 마지막 날"] & ~base["연휴 뒤 첫날"],
        "연휴 전날", "보통 날")
    add(base, "연휴 뒤 첫날", base["연휴 뒤 첫날"], ~base["연휴 전 마지막 날"] & ~base["연휴 뒤 첫날"],
        "연휴 뒤", "보통 날")

    # 6) 휴가철(7/20–8/14 출근예정이 400명대 초반으로 떨어진 기간) — 100명당으로도 달라지는지
    vac = (base["d"] >= "2026-07-20") & (base["d"] <= "2026-08-14")
    add(base, "휴가철(7/20–8/14)", vac, ~vac, "휴가철", "그 밖", "")

    # 7) 겹침 — 금요일 + 월급날, 비 + 금요일
    pay = df[df["월급날"] == 1]
    add(df, "월급날이 금요일", (df["월급날"] == 1) & (df["요일"] == "금"),
        (df["월급날"] == 1) & (df["요일"] != "금"), "금요일 월급날", "다른 요일 월급날")
    add(base, "비 오는 금요일", (base["요일"] == "금") & (base["날씨"] == "비"),
        (base["요일"] == "금") & (base["날씨"] == "맑음"), "비 오는 금", "맑은 금")
    add(base, "비 오는 날의 샐러드", (base["메인메뉴"] == "샐러드") & (base["날씨"] == "비"),
        (base["메인메뉴"] == "샐러드") & (base["날씨"] != "비"), "비+샐러드", "샐러드(비 아님)")

    # 8) 샐러드 — 믿음 3의 꼴찌 쪽(메모의 공식 ×0.9와 같은 이야기인지)
    add(base, "샐러드 날", base["메인메뉴"] == "샐러드", base["메인메뉴"] != "샐러드", "샐러드", "다른 메뉴",
        "공식의 ×0.9와 같은 방향")
    add(base, "생선구이 날", base["메인메뉴"] == "생선구이", base["메인메뉴"] != "생선구이", "생선구이", "다른 메뉴")

    # 9) 계절 — 겨울(12–2월) vs 봄 · 가을(3–5 · 9–11월)
    m = base["달"]
    add(base, "겨울(12–2월)", m.isin([12, 1, 2]), m.isin([3, 4, 5, 9, 10, 11]), "겨울", "봄 · 가을")

    res = pd.DataFrame(rows)
    order = {"유효": 0, "후보": 1, "차이 작음": 2}
    res = res.assign(_o=res["판정"].map(order), _a=res["차이"].abs()).sort_values(["_o", "_a"],
                                                                                 ascending=[True, False])

    # 추가 점검: 휴가철 절대 인원(100명당이 아니라 명)
    vac_all = df[(df["d"] >= "2026-07-20") & (df["d"] <= "2026-08-14")]
    other = df[~df.index.isin(vac_all.index)]

    L = ["# 한빛식당(가상) — 정해진 규칙 말고 다른 규칙 찾기\n",
         "- 데이터: `workbench/day3/outputs/lunch_clean.csv` · 코드: `scripts/lunch_explore.py`",
         "- 잣대: 출근 100명당 식수. 2명 이상 차이 나면 '차이 있음'(감 검증과 같은 선).",
         f"- 유효 = 전체 차이 2명 이상 + 앞 반({df[df['기간']=='앞']['날짜'].min()}–{df[df['기간']=='앞']['날짜'].max()})"
         f" · 뒤 반({df[df['기간']=='뒤']['날짜'].min()}–{df[df['기간']=='뒤']['날짜'].max()}) 둘 다 같은 방향 2명 이상"
         f" + 해당 날 {MIN_N}일 이상. 전체만 맞으면 '후보'.",
         "- 행사 비교는 행사 날 vs 보통 날, 나머지는 보통 날(행사 없고 월급날 아님) 안에서 비교.\n",
         "| 판정 | 규칙 | A | B | 차이(A−B) | 앞 반 | 뒤 반 | 비고 |",
         "|---|---|---|---|---:|---:|---:|---|"]
    for _, r in res.iterrows():
        L.append(f"| {r['판정']} | {r['규칙']} | {r['A']} | {r['B']} | {r['차이']:+.1f} | "
                 f"{r['앞 반']:+.1f} | {r['뒤 반']:+.1f} | {r['메모']} |")
    L += ["", "## 덧붙임 — 휴가철 절대 인원",
          f"- 7/20–8/14 하루 평균 출근예정 {vac_all['출근예정'].mean():.0f}명 · 식수 {vac_all['식수'].mean():.0f}명"
          f" / 그 밖 출근예정 {other['출근예정'].mean():.0f}명 · 식수 {other['식수'].mean():.0f}명",
          "", "## 주의",
          "- '연휴 앞뒤'는 정제된 표에서 평일이 비는 곳으로 찾음. 식수 빈칸 · 불가능한 식수로 빠진 날도 빈 날로 잡힐 수 있음 — 확인 필요.",
          "- 날 수가 적은 규칙(10일 미만)은 우연일 수 있음. 함께 움직인 것일 뿐 원인은 사람이 확인함."]
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")

    pd.set_option("display.width", 200)
    print(res.drop(columns=["_o", "_a"]).to_string(index=False))
    print(L[-5])
    print(f"→ {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
