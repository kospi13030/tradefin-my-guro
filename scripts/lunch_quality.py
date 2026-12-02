"""한빛식당(가상) 점심 기록 진단 — 원본은 읽기만 하고, 엉망인 곳을 종류별로 센다.

실행: uv run python scripts/lunch_quality.py
입력: labs/day3/lab-c/hanbit_lunch_log.csv (UTF-8 BOM, 읽기만)
출력: workbench/day3/outputs/lunch_quality.md
"""

import re
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "labs/day3/lab-c/hanbit_lunch_log.csv"
OUT = ROOT / "workbench/day3/outputs/lunch_quality.md"

STD_WEEKDAY = {"월", "화", "수", "목", "금"}
WEEKDAY_TO_NUM = {
    "월": 0, "화": 1, "수": 2, "목": 3, "금": 4, "토": 5, "일": 6,
    "Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6,
}
KOR_DAYS = "월화수목금토일"
STD_WEATHER = {"맑음", "흐림", "비", "눈"}
MENU_VARIANTS = {"돈까스", "카레라이스", "제육", "치킨마요덮밥", "김치 찌개"}
EVENT_VARIANTS = {"외부손님", "전사교육"}


def parse_date(s: str):
    """진단용 날짜 해석(원본은 바꾸지 않음). 못 읽으면 None."""
    s = s.strip()
    m = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s)
    if m:
        return date(int(m[1]), int(m[2]), int(m[3]))
    m = re.fullmatch(r"(\d{1,2})월\s*(\d{1,2})일", s)
    if m:
        mon, day = int(m[1]), int(m[2])
        return date(2025 if mon >= 10 else 2026, mon, day)
    return None


def weekday_num(s: str):
    s = s.strip()
    if s in WEEKDAY_TO_NUM:
        return WEEKDAY_TO_NUM[s]
    if s.endswith("요일") and s[:-2] in WEEKDAY_TO_NUM:
        return WEEKDAY_TO_NUM[s[:-2]]
    return None


def to_int(s: str):
    try:
        return int(float(s))
    except ValueError:
        return None


def md_cell(v) -> str:
    return "(빈칸)" if v == "" else str(v).replace("|", "\\|")


def main() -> None:
    df = pd.read_csv(SRC, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    df["줄"] = df.index + 2  # CSV 파일 줄 번호(머리줄 = 1)
    df["_날짜"] = df["날짜"].map(parse_date)
    holiday = df["비고"] == "휴무"
    work = ~holiday

    # ---- 1. 기본 ----
    n_rows = len(df)
    cols = [c for c in df.columns if c not in ("줄", "_날짜")]
    unparsed = df[df["_날짜"].isna()]
    d_min, d_max = df["_날짜"].dropna().min(), df["_날짜"].dropna().max()

    # ---- 2. 엉망 종류별 ----
    issues = []  # (종류, mask, 보여 줄 열, 덧붙임)

    def add(name, mask, col, note=""):
        issues.append((name, mask, col, note))

    date_mixed = ~df["날짜"].str.fullmatch(r"\d{4}-\d{2}-\d{2}")
    fmt_counts = {
        "YYYY/MM/DD": int(df["날짜"].str.fullmatch(r"\d{4}/\d{1,2}/\d{1,2}").sum()),
        "YYYY.M.D": int(df["날짜"].str.fullmatch(r"\d{4}\.\d{1,2}\.\d{1,2}").sum()),
        "M월 D일": int(df["날짜"].str.fullmatch(r"\d{1,2}월\s*\d{1,2}일").sum()),
    }
    add("날짜 형식 섞임", date_mixed, "날짜",
        " · ".join(f"`{k}` {v}줄" for k, v in fmt_counts.items()))

    wd_mixed = ~df["요일"].isin(STD_WEEKDAY)
    n_wd_long = int(df["요일"].str.endswith("요일").sum())
    n_wd_eng = int(df["요일"].str.fullmatch(r"[A-Za-z]+").sum())
    add("요일 표기 섞임", wd_mixed, "요일", f"`○요일` {n_wd_long}줄 · 영어 {n_wd_eng}줄")

    def wd_wrong(r):
        w = weekday_num(r["요일"])
        return r["_날짜"] is not None and w is not None and w != r["_날짜"].weekday()

    wd_wrong_mask = df.apply(wd_wrong, axis=1)
    add("(참고) 적힌 요일 ≠ 날짜의 실제 요일", wd_wrong_mask, "날짜,요일", "")

    dup_mask = df["_날짜"].notna() & df.duplicated("_날짜", keep=False)
    n_dup_dates = df.loc[dup_mask, "_날짜"].nunique()
    add("같은 날짜가 두 줄", dup_mask, "날짜,식수,비고", f"날짜 {n_dup_dates}개")

    add("휴무 줄", holiday, "날짜,비고", "")

    meal_blank = df["식수"] == ""
    add("식수 빈칸", meal_blank, "날짜,식수,비고", "")

    att = df["출근예정"].map(to_int)
    meal = df["식수"].map(to_int)
    impossible = pd.Series(
        [
            bool(w and a is not None and m is not None and (m > a or m < a * 0.2))
            for w, a, m in zip(work, att, meal)
        ],
        index=df.index,
    )
    n_over = int(sum(1 for i in df.index[impossible] if meal[i] > att[i]))
    n_under = int(impossible.sum()) - n_over
    add("불가능해 보이는 식수", impossible, "날짜,출근예정,식수",
        f"출근예정보다 많음 {n_over}줄 · 20% 미만 {n_under}줄")

    weather_bad = work & ~df["날씨"].isin(STD_WEATHER)
    n_weather_blank = int((work & (df["날씨"] == "")).sum())
    weather_vals = sorted(set(df.loc[weather_bad & (df["날씨"] != ""), "날씨"]))
    add("날씨 표기 섞임", weather_bad, "날짜,날씨",
        f"빈칸 {n_weather_blank}줄 포함 · 나온 값: " + " · ".join(f"`{v}`" for v in weather_vals))

    temp_unit = df["최고기온"].str.contains("℃|°C", regex=True)
    temp_blank = work & (df["최고기온"] == "")
    n_c1 = int(df["최고기온"].str.contains("℃").sum())
    n_c2 = int(df["최고기온"].str.contains("°C").sum())
    add("최고기온 단위(℃ · °C)", temp_unit, "날짜,최고기온", f"`℃` {n_c1}줄 · `°C` {n_c2}줄")
    add("최고기온 빈칸(휴무 제외)", temp_blank, "날짜,최고기온", "")

    menu_var = df["메인메뉴"].isin(MENU_VARIANTS)
    event_var = df["행사"].isin(EVENT_VARIANTS)
    menu_cnt = df.loc[menu_var, "메인메뉴"].value_counts()
    event_cnt = df.loc[event_var, "행사"].value_counts()
    add("메뉴 이름 섞임", menu_var, "날짜,메인메뉴",
        " · ".join(f"`{k}` {v}" for k, v in menu_cnt.items()))
    add("행사 이름 섞임", event_var, "날짜,행사",
        " · ".join(f"`{k}` {v}" for k, v in event_cnt.items()))

    att_blank = df["출근예정"] == ""
    add("출근예정 빈칸", att_blank, "날짜,요일,출근예정", "")

    # ---- 3. 비고 ----
    memo = df.loc[df["비고"] != "", "비고"].value_counts()

    # ---- 4. 사람이 정할 줄 ----
    decide = []
    for i in df.index[impossible]:
        r = df.loc[i]
        why = "식수가 출근예정보다 많음" if meal[i] > att[i] else "식수가 출근예정의 20% 미만"
        decide.append((r, why + " — 뺄지 · 보정할지"))
    for d, g in df[dup_mask].groupby("_날짜"):
        if not g["비고"].str.contains("재집계").any():
            same = (g[cols].nunique() == 1).all()
            for _, r in g.iterrows():
                decide.append((r, "같은 날짜 두 줄 · `재집계` 표시 없음 — "
                               + ("두 줄 내용이 같음" if same else "두 줄 내용이 다름")))
    for i in df.index[wd_wrong_mask]:
        decide.append((df.loc[i], "(참고) 적힌 요일과 날짜가 안 맞음 — 날짜가 맞는지 확인 필요"))

    # ---- 보고서 쓰기 ----
    L = []
    L.append("# 한빛식당(가상) 점심 기록 — 데이터 진단\n")
    L.append(f"- 원본: `labs/day3/lab-c/hanbit_lunch_log.csv` (읽기만, 고치지 않음)")
    L.append("- 만든 코드: `scripts/lunch_quality.py` — 이 문서의 숫자는 모두 이 코드가 센 값임")
    L.append("- 줄 번호는 CSV 파일의 줄 번호(머리줄 = 1)\n")

    L.append("## 1. 기본\n")
    L.append("| 항목 | 값 |\n|---|---|")
    L.append(f"| 데이터 줄 수(머리줄 제외) | {n_rows} |")
    L.append(f"| 열 수 | {len(cols)} |")
    L.append(f"| 열 이름 | {' · '.join(cols)} |")
    L.append(f"| 날짜 범위(진단용 해석) | {d_min} – {d_max} |")
    L.append(f"| 날짜를 못 읽은 줄 | {len(unparsed)} |\n")
    L.append("> 연도 없는 `M월 D일`은 10–12월 → 2025년, 1–9월 → 2026년으로 읽음(정제 규칙 R1과 같은 기준).\n")

    L.append("## 2. 엉망인 곳 — 종류별\n")
    L.append("| 종류 | 줄 수 | 예시 1 | 예시 2 | 덧붙임 |\n|---|---:|---|---|---|")
    for name, mask, col, note in issues:
        sub = df[mask]
        ex = []
        for _, r in sub.head(2).iterrows():
            ex.append(f"{r['줄']}줄: " + " / ".join(f"`{md_cell(r[c])}`" for c in col.split(",")))
        ex += ["—"] * (2 - len(ex))
        L.append(f"| {name} | {int(mask.sum())} | {ex[0]} | {ex[1]} | {note} |")
    L.append("")
    L.append("- 날씨 · 최고기온은 휴무 줄(값이 모두 빈칸)을 빼고 셈.")
    L.append("- 불가능해 보이는 식수: 휴무 · 식수 빈칸 줄을 빼고, 식수 > 출근예정 또는 식수 < 출근예정 × 20%.")
    L.append("- 출근예정 빈칸 줄은 출근예정이 없어 '불가능해 보이는 식수'를 판정하지 못함.\n")

    L.append("## 3. 비고 열에 나오는 글\n")
    L.append("| 비고 | 줄 수 |\n|---|---:|")
    for k, v in memo.items():
        L.append(f"| {md_cell(k)} | {v} |")
    L.append(f"| (빈칸) | {int((df['비고'] == '').sum())} |\n")

    L.append("## 4. 사람이 정해야 할 줄\n")
    L.append("| 줄 | 날짜 | 요일 | 출근예정 | 식수 | 비고 | 왜 |\n|---:|---|---|---:|---:|---|---|")
    for r, why in decide:
        L.append(f"| {r['줄']} | {md_cell(r['날짜'])} | {md_cell(r['요일'])} | {md_cell(r['출근예정'])} "
                 f"| {md_cell(r['식수'])} | {md_cell(r['비고'])} | {why} |")
    L.append("")
    L.append("- `수기 집계` 줄을 뺄지 · ×10 보정할지는 정제 단계(R6)에서 수강생이 정함.")
    L.append("- 적힌 요일 ≠ 실제 요일인 줄은 정제 규칙 R2가 날짜로 요일을 다시 계산함. 날짜 자체가 틀렸을 가능성은 확인 필요.")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")

    # ---- 콘솔 요약 ----
    print(f"줄 수 {n_rows} · 날짜 범위 {d_min} – {d_max} · 못 읽은 날짜 {len(unparsed)}")
    for name, mask, _, note in issues:
        print(f"  {name}: {int(mask.sum())}  {note}")
    print("비고:", dict(memo))
    print("사람이 정할 줄:")
    for r, why in decide:
        print(f"  {r['줄']}줄 {r['날짜']} {r['요일']} 출근 {r['출근예정']} 식수 {r['식수']} 비고 {r['비고']} — {why}")
    print(f"→ {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
