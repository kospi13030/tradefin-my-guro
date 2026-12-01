"""2일차: d2_start.xlsx · buyers 시트 진단 (읽기 전용).

원본은 고치지 않는다. 열별 타입 · 결측 · 표기 종류 · 의심 값과 열 간 정합성을 출력한다.
결과 해석은 workbench/day2/outputs/profile.md 에 정리했다.

실행: uv run python scripts/d2_diagnose_buyers.py
"""

import re
import sys

import pandas as pd

SRC = "data/checkpoints/d2_start.xlsx"
DASHES = {"", "-", "N/A", "n/a", "NA", "null"}
AR_BUCKETS = ["ar_current", "ar_1_30", "ar_31_60", "ar_61_90", "ar_91p"]
FIN = [
    "current_assets", "current_liabilities", "total_liabilities", "equity",
    "accounts_receivable", "revenue", "operating_income",
]


def to_number(v):
    """진단용 숫자 변환: 콤마 · 공백 · 통화코드 제거, 'k'는 ×1000. 원본은 바꾸지 않는다."""
    if not isinstance(v, str):
        return float(v)
    t = v.strip().replace(",", "")
    mult = 1.0
    if t.lower().endswith("k"):
        mult, t = 1000.0, t[:-1]
    t = re.sub(r"[A-Za-z\s]", "", t)
    return float(t) * mult


def profile_columns(df: pd.DataFrame) -> None:
    print("## 1. 열별 진단")
    for c in df.columns:
        s = df[c]
        nn = s.dropna()
        types = nn.map(lambda v: type(v).__name__).value_counts().to_dict()
        dashes = int(nn.astype(str).str.strip().isin(DASHES).sum())
        print(f"- {c}: null={int(s.isna().sum())} dash/blank={dashes} types={types} nunique={nn.nunique()}")
        if nn.nunique() <= 25:
            print(f"    값: {nn.astype(str).value_counts().to_dict()}")
            continue
        strs = nn[nn.map(lambda v: isinstance(v, str))]
        odd = strs[~strs.str.fullmatch(r"-?\d+(\.\d+)?")]
        if len(odd) and c != "buyer_id":
            print(f"    숫자 아닌 문자열: {odd.tolist()}")
        num = pd.to_numeric(nn, errors="coerce").dropna()
        if len(num):
            print(f"    min={num.min()} median={num.median()} max={num.max()} 음수={int((num < 0).sum())}")


def check_consistency(df: pd.DataFrame) -> None:
    print("\n## 2. 열 간 정합성")
    d = df.copy()
    for c in ["ar_balance"] + AR_BUCKETS:
        d[c] = d[c].map(to_number)
    d["bucket_sum"] = d[AR_BUCKETS].sum(axis=1)
    d["diff"] = d["ar_balance"] - d["bucket_sum"]
    bad = d.loc[d["diff"].abs() > 0.5, ["buyer_id", "currency", "ar_balance", "bucket_sum", "diff"]]
    print(f"- ar_balance ≠ 버킷 합: {len(bad)}행")
    print(bad.to_string(index=False))

    str_cells = df[["ar_balance"] + AR_BUCKETS].map(lambda v: isinstance(v, str)).sum()
    print(f"- ar_* 문자열 셀: {str_cells.to_dict()} (합 {int(str_cells.sum())})")

    print(f"- currency 표기: {df['currency'].value_counts().to_dict()}")
    crc_dash = sorted(df.loc[df["oecd_crc"].astype(str) == "-", "country_code"].unique())
    print(f"- oecd_crc '-' 국가: {crc_dash}")

    contra = df[(df["max_dpd"] < df["avg_days_late_12m"].astype(float))]
    print(f"- avg_days_late_12m > max_dpd: {contra['buyer_id'].tolist()}")

    struct = df[(df["invoices_12m"] == 0)]
    print(f"- 송장 0건 {len(struct)}곳, 그중 avg_days_late 결측 {int(struct['avg_days_late_12m'].isna().sum())}곳; "
          f"전체 avg_days_late 결측 {int(df['avg_days_late_12m'].isna().sum())}")

    all_null = df[df[FIN].isna().all(axis=1)]["buyer_id"].tolist()
    partial = int((df[FIN].isna().any(axis=1) & ~df[FIN].isna().all(axis=1)).sum())
    print(f"- 재무 7열 전부 결측 {len(all_null)}곳: {all_null}")
    print(f"- 재무 부분 결측 {partial}곳")
    print(f"- 자본잠식(equity<0): {df.loc[df['equity'].astype(float) < 0, 'buyer_id'].tolist()}")

    lab = df[["buyer_id", "max_dpd", "late_30d"]]
    print(f"- late_30d=1 & max_dpd<=3: {lab[(lab.late_30d == 1) & (lab.max_dpd <= 3)].buyer_id.tolist()}")
    print(f"- late_30d=0 & max_dpd>30: {lab[(lab.late_30d == 0) & (lab.max_dpd > 30)].buyer_id.tolist()}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    df = pd.read_excel(SRC, sheet_name="buyers", dtype=object)
    print(f"# {SRC} · buyers  shape={df.shape}\n")
    profile_columns(df)
    check_consistency(df)


if __name__ == "__main__":
    main()
