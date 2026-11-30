"""1일차 EDA: 진단 결과를 반영한 분석용 표를 메모리에서 만든다 (원본 수정 · 파일 저장 없음).

사용: from scripts.d1_eda_prep import load_analysis_table
      df, log = load_analysis_table()
단독 실행: uv run python scripts/d1_eda_prep.py  → 정리 로그만 찍음

입력(읽기만):
  data/day1/d1_buyers_raw.xlsx 시트 buyers
  workbench/day1/outputs/d1_code_table.csv (결제조건 원래 표기 → 표준 코드)

정리 규칙 (근거: workbench/day1/outputs/d1_quality_report.md)
  R1 중복: buyer_id별 엑셀 첫 행만 남김 (B047 완전 중복 · B094 · B114 이름 구두점만 다름) → 153→150행
  R2 max_dpd_days 숫자화: '90일'→90, '381 days'→381 (단위만 떼어냄)
     '-'(B058) · '확인중'(B066) 은 숫자로 바꾸지 않음(결측, dpd_status='확인 필요')
  R3 연체 여부 is_overdue = max_dpd_days > 0
     예외(담당자 결정): B066은 일수는 모르나 미납액(USD 10,610)이 있어 연체(True)로 포함
     B058은 판단 불가 → is_overdue 결측, 연체 비율의 분모에서 제외
  R4 결제방식: payment_terms_raw를 코드표 '원래 표기'와 글자 그대로(공백 포함) 맞춰 pay_code 부여.
     '검토 필요'는 별도 범주로 그대로 둠. 매칭 실패는 '매핑 없음'(0건이어야 함)
  R5 국가: country(표기 29종)가 아니라 country_code(ISO alpha-3, 20종) 기준
"""
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/day1/d1_buyers_raw.xlsx"
CODE_TABLE = ROOT / "workbench/day1/outputs/d1_code_table.csv"

DPD_UNKNOWN = {"-", "확인중"}      # R2: 숫자로 바꾸지 않는 값
OVERDUE_OVERRIDE = {"B066": True}  # R3: 담당자 결정 예외


def parse_dpd(v):
    """R2: 숫자는 그대로, '90일'·'381 days'처럼 숫자+단위면 숫자만, 그 밖은 결측."""
    if pd.isna(v):
        return pd.NA
    if isinstance(v, (int, float)):
        return int(v)
    s = str(v).strip()
    if s in DPD_UNKNOWN:
        return pd.NA
    m = re.fullmatch(r"(\d+)\s*(일|days?)?", s, flags=re.IGNORECASE)
    return int(m.group(1)) if m else pd.NA


def load_analysis_table():
    raw = pd.read_excel(SRC, sheet_name="buyers", dtype=object)
    raw.insert(0, "excel_row", raw.index + 2)
    log = {"원본 행": len(raw)}

    # R1
    df = raw.drop_duplicates("buyer_id", keep="first").copy()
    log["R1 중복 제거 후 행"] = len(df)
    log["R1 제거된 엑셀 행"] = raw.loc[~raw.index.isin(df.index), "excel_row"].tolist()

    # R2
    df["max_dpd_days"] = df["max_dpd_days"].map(parse_dpd).astype("Int64")
    unknown = df["max_dpd_days"].isna()
    df["dpd_status"] = unknown.map({True: "확인 필요", False: "숫자"})
    log["R2 일수 확인 필요"] = df.loc[unknown, "buyer_id"].tolist()

    # R3
    df["is_overdue"] = (df["max_dpd_days"] > 0).astype("boolean")
    for bid, val in OVERDUE_OVERRIDE.items():
        df.loc[df["buyer_id"] == bid, "is_overdue"] = val
    log["R3 연체 여부 결측(분모 제외)"] = df.loc[df["is_overdue"].isna(), "buyer_id"].tolist()

    # R4
    codes = pd.read_csv(CODE_TABLE, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    mapping = dict(zip(codes["원래 표기"], codes["표준 코드"]))
    df["pay_code"] = df["payment_terms_raw"].map(mapping).fillna("매핑 없음")
    log["R4 매핑 없음"] = int((df["pay_code"] == "매핑 없음").sum())

    df = df.reset_index(drop=True)
    return df, log


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    d, lg = load_analysis_table()
    for k, v in lg.items():
        print(f"{k}: {v}")
    print(d["pay_code"].value_counts().to_string())
