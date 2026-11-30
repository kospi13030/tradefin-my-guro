"""1일차: d1_buyers_raw.xlsx 데이터 사전용 프로파일.

실행: uv run python scripts/d1_data_dictionary.py
입력: data/day1/d1_buyers_raw.xlsx 의 buyers 시트 (읽기만)
출력: 화면 출력만 — 결측 수 · 범위 · 표기 유형. 사전 본문(workbench/day1/outputs/d1_data_dictionary.md)의 숫자 근거.
"""
import re

import pandas as pd

SRC = "data/day1/d1_buyers_raw.xlsx"


def is_num(x) -> bool:
    return isinstance(x, (int, float)) and not pd.isna(x)


def main() -> None:
    df = pd.read_excel(SRC, sheet_name="buyers")
    print("행", len(df), "열", df.shape[1])

    print("\n[열별 결측 수 · 고유값 수]")
    print(pd.DataFrame({"결측": df.isna().sum(), "고유": df.nunique()}).to_string())

    print("\n[buyer_id 중복]")
    dup = df[df["buyer_id"].duplicated(keep=False)].sort_values("buyer_id")
    print(dup[["buyer_id", "buyer_name", "country"]].to_string())

    print("\n[country ↔ country_code 짝]")
    print(df.groupby(["country_code", "country"]).size().to_string())

    print("\n[segment × buyer_type]")
    print(pd.crosstab(df["buyer_type"], df["segment"]).to_string())
    print("\n[industry × segment]")
    print(pd.crosstab(df["industry"].fillna("(결측)"), df["segment"]).to_string())

    for col in ["ar_balance", "max_dpd_days", "overdue_amount", "oecd_crc"]:
        s = df[col]
        nonnum = s[~s.map(is_num) & s.notna()]
        nums = pd.to_numeric(s[s.map(is_num)])
        print(f"\n[{col}] 숫자 {len(nums)}개, 범위 {nums.min()}~{nums.max()}, 0인 행 {(nums == 0).sum()}, "
              f"음수 {(nums < 0).sum()}, 결측 {s.isna().sum()}")
        print("  숫자가 아닌 값:", nonnum.tolist())

    print("\n[since_date 표기 유형]")
    pats = {
        "YYYY-MM-DD": r"^\d{4}-\d{2}-\d{2}$",
        "YYYY.M.D": r"^\d{4}\.\d{1,2}\.\d{1,2}$",
        "DD/MM/YYYY 또는 MM/DD/YYYY": r"^\d{2}/\d{2}/\d{4}$",
        "Mon D YYYY": r"^[A-Z][a-z]{2} \d{1,2} \d{4}$",
    }
    s = df["since_date"].astype(str)
    left = pd.Series(True, index=s.index)
    for name, p in pats.items():
        m = s.str.match(p)
        print(f"  {name}: {m.sum()}  예) {s[m].head(2).tolist()}")
        left &= ~m
    print("  기타:", s[left].tolist())
    slash = s[s.str.match(pats["DD/MM/YYYY 또는 MM/DD/YYYY"])]
    a = slash.str.slice(0, 2).astype(int)
    b = slash.str.slice(3, 5).astype(int)
    print(f"  슬래시형 중 앞>12 {(a > 12).sum()} · 뒤>12 {(b > 12).sum()} · 둘 다 ≤12(일/월 모호) {((a <= 12) & (b <= 12)).sum()}")
    parsed = pd.to_datetime(s, errors="coerce", format="mixed", dayfirst=True)
    print("  파싱 범위(일/월 모호분은 dayfirst 가정):", parsed.min().date(), "~", parsed.max().date())

    print("\n[숫자 열 범위]")
    num_cols = ["pay_score", "revenue_usd_fy2025", "current_ratio_fy2025",
                "debt_to_equity_fy2025", "dso_fy2025", "op_margin_fy2025"]
    print(df[num_cols].describe().T[["count", "min", "50%", "max"]].to_string())
    print("  debt_to_equity < 0 행:", int((df["debt_to_equity_fy2025"] < 0).sum()))
    print("  op_margin < 0 행:", int((df["op_margin_fy2025"] < 0).sum()))
    print("  pay_score 값:", sorted(df["pay_score"].dropna().unique().tolist()))

    print("\n[재무 미수령 문장과 재무 결측]")
    nr = df["fin_summary_text"].str.contains("not received", case=False)
    print("  'not received' 행", int(nr.sum()), "· 그중 revenue 결측", int(df.loc[nr, "revenue_usd_fy2025"].isna().sum()))
    print("  'not disclosed' 언급 행", int(df["fin_summary_text"].str.contains("not disclosed", case=False).sum()))


if __name__ == "__main__":
    main()
