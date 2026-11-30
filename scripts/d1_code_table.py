"""1일차: payment_terms_raw 표기 → 표준 결제조건 코드 7개 매핑표.

실행: uv run python scripts/d1_code_table.py
입력: data/day1/d1_buyers_raw.xlsx (읽기만)
출력: workbench/day1/outputs/d1_code_table.csv (utf-8-sig)

원칙: 규칙에 걸리는 단어가 있으면 그 단어를 근거로 남긴다.
      7개 코드 어디에도 딱 맞지 않거나 단서가 부족하면 '검토 필요'로 두고 추측하지 않는다.
"""
import csv
import re
from pathlib import Path

import pandas as pd

SRC = Path("data/day1/d1_buyers_raw.xlsx")
OUT = Path("workbench/day1/outputs/d1_code_table.csv")
REVIEW = "검토 필요"

# 단어 경계 패턴 (DA가 DAYS에 걸리지 않도록 뒤에 숫자나 경계만 허용)
P_TT = re.compile(r"\bT/?T\b")
P_LC = re.compile(r"\bL/?C\b")
P_DP = re.compile(r"\bD/?P(?=\d|\b)")
P_DA = re.compile(r"\bD/?A(?=\d|\b)")
P_OA = re.compile(r"\bO/?A(?=\d|\b)")
P_DAYS = re.compile(r"\d+\s*(DAYS?|D)\b|\b(DA|OA|O/A|D/A)\s*\d+")


def classify(raw: str) -> tuple[str, str, str]:
    """(표준 코드, 판단 근거, 확신)을 돌려준다."""
    s = " ".join(str(raw).split()).upper()

    # 1) 한글 표기
    if "신용장" in s and "일람" in s:
        return "LC_SIGHT", "'신용장'+'일람불' = L/C at sight", "높음"

    # 2) 분할 결제: 30/70이 아닌 비율은 7개 코드에 없음
    if re.search(r"\b10%.*90%", s):
        return REVIEW, "'10% T/T advance + 90% O/A' — 선수 10%+외상 90% 혼합, 7개 코드에 해당 없음", "낮음"
    if re.search(r"30%.*ADVANCE.*70%", s):
        return "TT_SPLIT_30_70", "'30% T/T advance' + '70% ... after B/L'", "높음"
    if re.search(r"\b30\s*[/:]\s*70\b", s):
        return "TT_SPLIT_30_70", "'30/70'(또는 30:70) 비율 — 앞이 선수금이라는 관행 가정, 잔금 시점 표기 없음", "낮음"

    # 3) 선수금
    if P_TT.search(s) and ("IN ADVANCE" in s or "BEFORE SHIPMENT" in s):
        word = "in advance" if "IN ADVANCE" in s else "before shipment"
        return "TT_ADV", f"'T/T' + '{word}'", "높음"

    # 4) 신용장
    if P_LC.search(s):
        if "SIGHT" in s:
            return "LC_SIGHT", "'L/C' + 'at sight'", "높음"
        if "USANCE" in s:
            return "LC_USANCE", "'Usance' + 'L/C'", "높음"
        if P_DAYS.search(s):
            return "LC_USANCE", "'L/C' + 'N days' — 'usance' 단어 없이 기한만 있음", "낮음"
        return REVIEW, "'L/C'만 있고 일람/기한 구분 없음", "낮음"

    # 5) 추심
    if "DOCUMENTS AGAINST ACCEPTANCE" in s:
        return "DA", "'Documents against acceptance'", "높음"
    if "DOCUMENTS AGAINST PAYMENT" in s:
        return "DP", "'Documents against payment'", "높음"
    if P_DP.search(s):
        return "DP", "'D/P'(DP) 표기", "높음"
    if P_DA.search(s):
        return "DA", "'D/A'(DA) 표기", "높음"

    # 6) 외상(사후송금)
    if P_OA.search(s):
        return "OA", "'O/A'(OA) 표기", "높음"
    if re.search(r"\bOPEN\s+ACC(OUN)?T\b", s):
        return "OA", "'Open account'(open acct) 표기", "높음"
    if re.search(r"\bNET\s+\d+", s):
        return "OA", "'Net N' 송장 기준 외상 조건 — 'O/A' 단어는 없음", "낮음"

    # 7) T/T 후불: 별도 코드가 없어 OA로 묶되 확신 낮음
    if P_TT.search(s) and P_DAYS.search(s):
        return "OA", "'T/T' + 'N days'(선적 후 송금) — T/T 후불 코드가 없어 OA로 분류", "낮음"
    if P_TT.search(s):
        return REVIEW, "'T/T'만 있음 — 선수금인지 후불인지 단서 없음", "낮음"

    return REVIEW, "규칙에 걸리는 단어 없음", "낮음"


def main() -> None:
    df = pd.read_excel(SRC)
    counts = df["payment_terms_raw"].value_counts(dropna=False)
    rows = []
    for raw in counts.index:
        code, why, conf = classify(raw)
        rows.append({"원래 표기": raw, "표준 코드": code, "판단 근거(어느 단어로)": why, "확신(높음/낮음)": conf})
    table = pd.DataFrame(rows).sort_values(["표준 코드", "원래 표기"], key=lambda c: c.str.strip().str.lower())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    # 앞뒤 공백도 원래 표기 그대로 남도록 모든 칸을 따옴표로 감싼다
    table.to_csv(OUT, index=False, encoding="utf-8-sig", quoting=csv.QUOTE_ALL)

    summary = table.assign(건수=table["원래 표기"].map(counts)).groupby("표준 코드").agg(
        표기수=("원래 표기", "size"), 행수=("건수", "sum"))
    print(summary.to_string())
    print("합계 표기", len(table), "/ 행", int(counts.sum()), "/ 원본 행", len(df))


if __name__ == "__main__":
    main()
