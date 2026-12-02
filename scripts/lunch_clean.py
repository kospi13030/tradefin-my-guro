"""한빛식당(가상) 점심 기록 정제 — workbench/day3/outputs/lunch_rules.md 표를 순서대로 적용.

실행: uv run python scripts/lunch_clean.py
입력: labs/day3/lab-c/hanbit_lunch_log.csv (UTF-8 BOM, 읽기만)
출력: workbench/day3/outputs/lunch_clean.csv (UTF-8 BOM)
      workbench/day3/outputs/lunch_clean_log.md
"""

import math
import re
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "labs/day3/lab-c/hanbit_lunch_log.csv"
OUT_CSV = ROOT / "workbench/day3/outputs/lunch_clean.csv"
OUT_LOG = ROOT / "workbench/day3/outputs/lunch_clean_log.md"

# R6 '수기 집계' 줄 — 수강생 결정: 뺀다
HANDWRITTEN_DECISION = "뺀다"  # "뺀다" 또는 "×10 보정"

KOR_DAYS = "월화수목금토일"
WEEKDAY_TO_NUM = {
    "월": 0, "화": 1, "수": 2, "목": 3, "금": 4, "토": 5, "일": 6,
    "Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6,
}
WEATHER_MAP = {
    "맑": "맑음", "sunny": "맑음",
    "구름많음": "흐림", "cloudy": "흐림",
    "rain": "비", "우천": "비", "소나기": "비", "흐리고 비": "비",
    "snow": "눈",
    "": "모름",
}
MENU_MAP = {
    "돈까스": "돈가스", "카레라이스": "카레", "제육": "제육볶음",
    "치킨마요덮밥": "치킨마요", "김치 찌개": "김치찌개",
}
EVENT_MAP = {"외부손님": "외부 손님 방문", "전사교육": "전사 교육"}


def parse_date(s: str) -> date:
    s = s.strip()
    m = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s)
    if m:
        return date(int(m[1]), int(m[2]), int(m[3]))
    m = re.fullmatch(r"(\d{1,2})월\s*(\d{1,2})일", s)
    if m:
        mon, day = int(m[1]), int(m[2])
        return date(2025 if mon >= 10 else 2026, mon, day)
    raise ValueError(f"날짜를 읽을 수 없음: {s!r}")


def written_weekday(s: str):
    s = s.strip()
    if s.endswith("요일"):
        s = s[:-2]
    return WEEKDAY_TO_NUM.get(s)


def round_half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


def main() -> None:
    df = pd.read_csv(SRC, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    cols = list(df.columns)
    n_start = len(df)
    log = []  # (순서, 번호, 규칙, 고친/뺀 줄 수, 남은 줄 수)

    def record(order, rid, name, n):
        log.append((order, rid, name, n, len(df)))

    # 1. R1 날짜
    iso = df["날짜"].map(parse_date).map(lambda d: d.isoformat())
    n = int((iso != df["날짜"]).sum())
    df["날짜"] = iso
    record(1, "R1", "날짜 → YYYY-MM-DD", n)

    # 2. R2 요일 다시 계산(실제 요일과 달랐던 줄만 셈)
    actual = df["날짜"].map(lambda s: date.fromisoformat(s).weekday())
    written = df["요일"].map(written_weekday)
    n = int((written != actual).sum())
    df["요일"] = actual.map(lambda w: KOR_DAYS[w])
    record(2, "R2", "요일을 날짜에서 다시 계산(달랐던 줄)", n)

    # 3. R3 휴무 빼기
    mask = df["비고"] == "휴무"
    df = df[~mask].reset_index(drop=True)
    record(3, "R3", "휴무 줄 빼기", int(mask.sum()))

    # 4. R4 같은 날짜 두 줄 — 재집계 줄, 없으면 나중 줄
    keep = []
    for _, g in df.groupby("날짜", sort=False):
        re_rows = g[g["비고"].str.contains("재집계")]
        keep.append(re_rows.index[-1] if len(re_rows) else g.index[-1])
    n = len(df) - len(keep)
    df = df.loc[sorted(keep)].reset_index(drop=True)
    record(4, "R4", "같은 날짜 두 줄 → 한 줄", n)

    # 5. R5 식수 빈칸 빼기
    mask = df["식수"].str.strip() == ""
    df = df[~mask].reset_index(drop=True)
    record(5, "R5", "식수 빈칸 줄 빼기", int(mask.sum()))

    # 6. R10 출근예정 빈칸 — 같은 요일 바로 앞 기록 4개의 median(반올림)
    df = df.assign(_d=df["날짜"]).sort_values("_d", kind="stable").reset_index(drop=True)
    filled = 0
    for i in df.index[df["출근예정"].str.strip() == ""]:
        prev = df[(df["_d"] < df.at[i, "_d"]) & (df["요일"] == df.at[i, "요일"])
                  & (df["출근예정"].str.strip() != "")]
        last4 = prev.tail(4)["출근예정"].astype(float)
        if len(last4) < 4:
            raise ValueError(f"{df.at[i, '날짜']}: 같은 요일 앞 기록이 4개보다 적음 — 확인 필요")
        df.at[i, "출근예정"] = str(round_half_up(last4.median()))
        filled += 1
    df = df.drop(columns="_d")
    record(6, "R10", "출근예정 빈칸 채우기(같은 요일 앞 4개 median)", filled)

    # 7. R6 불가능한 식수 빼기 / 수기 집계 줄은 수강생 결정
    att = df["출근예정"].astype(float)
    meal = df["식수"].astype(float)
    hand = df["비고"] == "수기 집계"
    if HANDWRITTEN_DECISION == "×10 보정":
        df.loc[hand, "식수"] = (meal[hand] * 10).astype(int).astype(str)
        meal = df["식수"].astype(float)
        bad = ~hand & ((meal > att) | (meal < att * 0.2))
        n = int(bad.sum() + hand.sum())
    else:  # 뺀다
        bad = hand | (meal > att) | (meal < att * 0.2)
        n = int(bad.sum())
    df = df[~bad].reset_index(drop=True)
    record(7, "R6", f"불가능한 식수 빼기('수기 집계' 줄: {HANDWRITTEN_DECISION})", n)

    # 8. R7 날씨
    new = df["날씨"].map(lambda v: WEATHER_MAP.get(v.strip(), v.strip()))
    n = int((new != df["날씨"]).sum())
    df["날씨"] = new
    record(8, "R7", "날씨 → 맑음 · 흐림 · 비 · 눈(빈칸 → 모름)", n)

    # 9. R8 최고기온 단위 · 공백 떼기
    new = df["최고기온"].str.replace("℃", "", regex=False).str.replace("°C", "", regex=False) \
        .str.replace(r"\s+", "", regex=True)
    n = int((new != df["최고기온"]).sum())
    df["최고기온"] = new
    record(9, "R8", "최고기온 숫자만(빈칸은 빈칸)", n)

    # 10. R9 이름 통일(메뉴 + 행사 따로 세어 더함)
    menu_new = df["메인메뉴"].map(lambda v: MENU_MAP.get(v, v))
    event_new = df["행사"].map(lambda v: EVENT_MAP.get(v, v))
    n_menu = int((menu_new != df["메인메뉴"]).sum())
    n_event = int((event_new != df["행사"]).sum())
    df["메인메뉴"], df["행사"] = menu_new, event_new
    record(10, "R9", f"이름 통일(메뉴 {n_menu} + 행사 {n_event})", n_menu + n_event)

    # 마무리
    df["월급날"] = (df["월급날"].str.strip() == "Y").astype(int)
    df["출근예정"] = df["출근예정"].astype(float).astype(int)
    df["식수"] = df["식수"].astype(float).astype(int)
    df = df.sort_values("날짜", kind="stable").reset_index(drop=True)[cols]
    if df["날짜"].duplicated().any():
        raise ValueError("정제 뒤에도 같은 날짜가 남음 — 확인 필요")

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")

    L = ["# 한빛식당(가상) 점심 기록 — 정제 로그\n",
         "- 규칙: `workbench/day3/outputs/lunch_rules.md` · 코드: `scripts/lunch_clean.py`",
         "- 줄 수는 그 규칙을 적용할 때 남아 있는 줄에서 셈\n",
         f"처음 **{n_start}줄** → 남은 **{len(df)}줄**\n",
         "| 순서 | 규칙 | 할 일 | 고친(뺀) 줄 수 | 적용 뒤 남은 줄 |",
         "|---:|---|---|---:|---:|"]
    for o, rid, name, n, rem in log:
        L.append(f"| {o} | {rid} | {name} | {n} | {rem} |")
    L += ["",
          f"- '수기 집계' 줄: **{HANDWRITTEN_DECISION}**(수강생 결정, R6에서 처리)",
          f"- 날짜 범위: {df['날짜'].min()} – {df['날짜'].max()}",
          f"- 날씨 값: {' · '.join(f'{k} {v}' for k, v in df['날씨'].value_counts().items())}",
          f"- 최고기온 빈칸: {int((df['최고기온'] == '').sum())}줄(빈칸 그대로 둠)"]
    OUT_LOG.write_text("\n".join(L) + "\n", encoding="utf-8")

    print(f"처음 {n_start}줄 → 남은 {len(df)}줄")
    for o, rid, name, n, rem in log:
        print(f"  {o:>2}. {rid:<3} {name}: {n} (남은 {rem})")
    print(f"→ {OUT_CSV.relative_to(ROOT)} · {OUT_LOG.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
