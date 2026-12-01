"""2일차: buyers 시트 정제 — workbench/day2/rules/정제규칙.md 1–7칸을 그대로 옮긴 스크립트.

원본(data/)은 읽기만 한다. 결과:
  - workbench/day2/outputs/d2_buyers_clean.csv  (150행 × 25열, buyer_id 첫 열, late_30d 마지막 열)
  - workbench/day2/outputs/dq_report.md          (정제 전·후 비교)

실행 순서는 규칙 문서대로 1 통화 → 2 숫자 변환 → 7 USD 환산 → 4 단위 의심 → 3·5 결측·자본잠식 → 6 국가위험 → 7 환율 변화.
실행: uv run python scripts/clean_buyers.py
"""

import sys
from pathlib import Path

import pandas as pd

from d2_diagnose_buyers import to_number  # 콤마 · 공백 · 통화 글자 제거, 끝 'k'는 ×1,000

SRC_XLSX = Path("data/checkpoints/d2_start.xlsx")
SRC_FX_DAILY = Path("data/checkpoints/fx_krw_daily.csv")
OUT_DIR = Path("workbench/day2/outputs")
OUT_CSV = OUT_DIR / "d2_buyers_clean.csv"
OUT_REPORT = OUT_DIR / "dq_report.md"

ASOF = pd.Timestamp("2026-08-31")
UNIT_MULT = 10  # 잔액(USD) > 한도 × 10 이면 단위 의심
UNIT_DIV = 1_000

# 1. 통화: 원천 표기 → 표준 4종 (map_ccy 형식 raw → clean)
MAP_CCY = {
    "USD": "USD", "US$": "USD", "usd": "USD",
    "EUR": "EUR", "euro": "EUR",
    "JPY": "JPY", "yen": "JPY",
    "CNY": "CNY", "RMB": "CNY",
}
# fx_at_ref · fx_krw_daily 에서 쓰는 이름과 단위(엔화는 100엔당 원화)
FX_REF_CCY = {"USD": "USD", "EUR": "EUR", "CNY": "CNY", "JPY": "JPY100"}
FX_DAILY_COL = {"USD": "usd_krw", "EUR": "eur_krw", "CNY": "cny_krw", "JPY": "jpy100_krw"}
FX_UNIT = {"USD": 1, "EUR": 1, "CNY": 1, "JPY": 100}

BUCKETS = ["ar_current", "ar_1_30", "ar_31_60", "ar_61_90", "ar_91p"]
FIN_FLAG_COLS = ["current_assets", "current_liabilities", "total_liabilities", "equity", "revenue"]
FIN_RAW_COLS = FIN_FLAG_COLS[:4] + ["accounts_receivable", "revenue", "operating_income"]
RATIO_COLS = ["current_ratio", "debt_to_equity", "dso_buyer", "op_margin"]

OUT_COLS = [
    "buyer_id", "payment_method", "ccy_clean", "amt_num", "ar_balance_usd",
    "pct_current", "pct_ar_31p", "pct_91plus", "max_dpd", "avg_days_late",
    "late_ratio", "dpd_trend", "dispute_ratio", "current_ratio", "debt_to_equity",
    "dso_buyer", "op_margin", "fin_missing", "neg_equity", "country_risk",
    "crc_unclassified", "unit_flag", "fx_chg_30d", "fx_chg_30d_lag30", "late_30d",
]


def safe_div(num: pd.Series, den: pd.Series) -> pd.Series:
    """분모가 0이면 0 (사람 결정: 거래 · 잔액이 없으면 비율 0)."""
    return (num / den.where(den != 0)).fillna(0.0).where(den != 0, 0.0)


def rate_asof(fx: pd.DataFrame, col: str, day: pd.Timestamp) -> tuple[pd.Timestamp, float]:
    """그날 값, 없으면 직전 영업일 값."""
    s = fx.loc[:day, col].dropna()
    return s.index[-1], float(s.iloc[-1])


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    raw = pd.read_excel(SRC_XLSX, sheet_name="buyers", dtype=object)  # 읽기만
    fx_ref = pd.read_excel(SRC_XLSX, sheet_name="fx_at_ref")
    fx_daily = pd.read_csv(SRC_FX_DAILY, parse_dates=["date"]).set_index("date").sort_index()
    df = raw.copy()

    # ── 1. 통화 ───────────────────────────────────────────
    df["ccy_clean"] = df["currency"].map(MAP_CCY)
    unmapped = df.loc[df["ccy_clean"].isna(), "currency"].unique().tolist()
    if unmapped:
        raise SystemExit(f"매핑 안 된 통화 표기: {unmapped} — 규칙 1칸에 추가 후 다시 실행")

    # ── 2. 숫자 변환 ──────────────────────────────────────
    df["amt_num"] = df["ar_balance"].map(to_number)
    for c in BUCKETS:
        df[f"{c}_num"] = df[c].map(to_number)
    bucket_num = [f"{c}_num" for c in BUCKETS]
    df["bucket_sum"] = df[bucket_num].sum(axis=1)
    mismatch_before = df.loc[(df["amt_num"] - df["bucket_sum"]).abs() > 0.5,
                             ["buyer_id", "ccy_clean", "amt_num", "bucket_sum"]].copy()

    # ── 7-①. 기준일 환율로 USD 환산 ───────────────────────
    ref = fx_ref[pd.to_datetime(fx_ref["ref_date"]) == ASOF].set_index("ccy")
    krw_per_unit = {k: float(ref.loc[FX_REF_CCY[k], "krw_close"]) / FX_UNIT[k] for k in FX_REF_CCY}
    to_usd = {k: v / krw_per_unit["USD"] for k, v in krw_per_unit.items()}
    df["fx_to_usd"] = df["ccy_clean"].map(to_usd)
    df["ar_balance_usd"] = df["amt_num"] * df["fx_to_usd"]

    # ── 4. 단위 의심 ──────────────────────────────────────
    limit = df["credit_limit_usd"].astype(float)
    df["unit_flag"] = (df["ar_balance_usd"] > limit * UNIT_MULT).astype(int)
    unit_rows = df.loc[df["unit_flag"] == 1, ["buyer_id", "ccy_clean", "amt_num", "ar_balance_usd"]].copy()
    df.loc[df["unit_flag"] == 1, "amt_num"] = df["amt_num"] / UNIT_DIV
    df["ar_balance_usd"] = df["amt_num"] * df["fx_to_usd"]
    unit_after = int((df["ar_balance_usd"] > limit * UNIT_MULT).sum())
    mismatch_after = df.loc[(df["amt_num"] - df["bucket_sum"]).abs() > 0.5,
                            ["buyer_id", "ccy_clean", "amt_num", "bucket_sum"]].copy()

    # 잔액 구성비: 분모는 버킷 합(= 버킷 기준 잔액), 잔액 0이면 0
    df["pct_current"] = safe_div(df["ar_current_num"], df["bucket_sum"])
    df["pct_ar_31p"] = safe_div(df["ar_31_60_num"] + df["ar_61_90_num"] + df["ar_91p_num"], df["bucket_sum"])
    df["pct_91plus"] = safe_div(df["ar_91p_num"], df["bucket_sum"])

    # 연체 행태: 송장 0건 · 기간 내 거래 없음은 0
    inv = df["invoices_12m"].astype(float)
    df["max_dpd"] = df["max_dpd"].astype(float)
    df["avg_days_late"] = df["avg_days_late_12m"].astype(float).fillna(0.0)
    df["late_ratio"] = safe_div(df["late_invoices_12m"].astype(float), inv)
    df["dispute_ratio"] = safe_div(df["dispute_cnt_12m"].astype(float), inv)
    df["dpd_trend"] = (df["avg_dpd_last3m"].astype(float).fillna(0.0)
                       - df["avg_dpd_prev3m"].astype(float).fillna(0.0))

    # ── 3·5. 결측 · 자본잠식 ───────────────────────────────
    fin = df[FIN_RAW_COLS].astype(float)
    df["fin_missing"] = fin[FIN_FLAG_COLS].isna().any(axis=1).astype(int)
    df["neg_equity"] = (fin["equity"] <= 0).astype(int)  # 빈칸은 False → 0
    df["current_ratio"] = fin["current_assets"] / fin["current_liabilities"]
    df["debt_to_equity"] = (fin["total_liabilities"] / fin["equity"]).where(df["neg_equity"] == 0)
    df["dso_buyer"] = fin["accounts_receivable"] / fin["revenue"] * 365
    df["op_margin"] = fin["operating_income"] / fin["revenue"]

    medians, ratio_na_before, ratio_filled = {}, {}, {}
    for c in RATIO_COLS:
        ratio_na_before[c] = int(df[c].isna().sum())
        medians[c] = float(df[c].median())  # 대체 전 150행 그 열의 중위수
        fill_mask = df[c].isna()
        if c == "debt_to_equity":
            fill_mask &= df["neg_equity"] == 0  # 자본잠식 빈칸은 그대로
        ratio_filled[c] = int(fill_mask.sum())
        df.loc[fill_mask, c] = medians[c]

    # ── 6. 국가위험 ───────────────────────────────────────
    crc = df["oecd_crc"].astype(str).str.strip()
    df["crc_unclassified"] = (crc == "-").astype(int)
    df["country_risk"] = pd.to_numeric(crc.where(crc != "-", "0")).astype(int)

    # ── 7-②③. 환율 변화 ──────────────────────────────────
    chg30 = {k: float(ref.loc[FX_REF_CCY[k], "chg_30d"]) for k in FX_REF_CCY}
    d30 = ASOF - pd.Timedelta(days=30)
    d60 = ASOF - pd.Timedelta(days=60)
    lag_info, lag30 = {}, {}
    for k, col in FX_DAILY_COL.items():
        obs30, r30 = rate_asof(fx_daily, col, d30)
        obs60, r60 = rate_asof(fx_daily, col, d60)
        lag30[k] = r30 / r60 - 1
        lag_info[k] = (obs30, r30, obs60, r60)
    df["fx_chg_30d"] = df["ccy_clean"].map(chg30)
    df["fx_chg_30d_lag30"] = df["ccy_clean"].map(lag30)

    # ── 출력 ─────────────────────────────────────────────
    df["late_30d"] = df["late_30d"].astype(int)
    out = df[OUT_COLS].copy()
    assert len(out) == 150 and out["buyer_id"].is_unique
    assert out.columns[0] == "buyer_id" and out.columns[-1] == "late_30d"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT_CSV, index=False, encoding="utf-8")

    write_report(raw, out, mismatch_before, mismatch_after, unit_rows, unit_after,
                 krw_per_unit, chg30, lag30, lag_info, d30, d60,
                 medians, ratio_na_before, ratio_filled)
    print(f"저장: {OUT_CSV} {out.shape}")
    print(f"저장: {OUT_REPORT}")


def fmt(v: float, nd: int = 2) -> str:
    return f"{v:,.{nd}f}"


def write_report(raw, out, mismatch_before, mismatch_after, unit_rows, unit_after,
                 krw_per_unit, chg30, lag30, lag_info, d30, d60,
                 medians, ratio_na_before, ratio_filled) -> None:
    str_cells_before = int(raw[["ar_balance"] + BUCKETS].map(lambda v: isinstance(v, str)).sum().sum())
    num_cols = ["amt_num", "ar_balance_usd"]
    str_cells_after = int(out[num_cols].map(lambda v: isinstance(v, str)).sum().sum())
    fin_raw_na = int(raw[FIN_RAW_COLS].isna().sum().sum())
    crc_dash_before = int((raw["oecd_crc"].astype(str).str.strip() == "-").sum())
    out_na = out.isna().sum()
    out_na = out_na[out_na > 0]

    L = []
    L.append("# 데이터 품질 보고서 — buyers 정제 전·후 (2일차)\n")
    L.append("- 입력: `data/checkpoints/d2_start.xlsx`(시트 buyers · fx_at_ref) · `data/checkpoints/fx_krw_daily.csv` — 읽기만 함")
    L.append(f"- 출력: `{OUT_CSV.as_posix()}` ({len(out)}행 × {out.shape[1]}열)")
    L.append("- 규칙: `workbench/day2/rules/정제규칙.md` 1–7칸 · 코드: `scripts/clean_buyers.py`")
    L.append(f"- 기준일: {ASOF.date()}\n")
    L.append("이 보고서의 숫자는 모두 스크립트가 계산해 자동으로 쓴 값임.\n")

    L.append("## 1. 전·후 건수\n")
    L.append("| 항목 | 정제 전 | 정제 후 | 처리 |")
    L.append("|---|---|---|---|")
    L.append(f"| 통화 표기 종류 | {raw['currency'].nunique()} | {out['ccy_clean'].nunique()} | 규칙 1: 매핑해 4종으로 통일 |")
    L.append(f"| 글자 섞인 금액 칸 (ar_balance + 버킷 5열) | {str_cells_before} | {str_cells_after} | 규칙 2: 콤마 · 공백 · 통화 글자 제거, k → ×1,000 |")
    L.append(f"| 잔액 ≠ 버킷 합 | {len(mismatch_before)} | {len(mismatch_after)} | 규칙 4 단위 보정 후 남은 것은 아래 3절 |")
    L.append(f"| 단위 의심 (USD 잔액 > 한도 × {UNIT_MULT}) | {len(unit_rows)} | {unit_after} | 규칙 4: unit_flag=1 후 ÷{UNIT_DIV:,} |")
    L.append(f"| 재무 원값 결측 칸 (7열 합) | {fin_raw_na} | (원값은 결과에 없음) | 규칙 3: 원값은 채우지 않음 |")
    for c in RATIO_COLS:
        left = ratio_na_before[c] - ratio_filled[c]
        L.append(f"| {c} 빈칸 | {ratio_na_before[c]} | {left} | 규칙 3: 중위수 {medians[c]:.4f}로 {ratio_filled[c]}칸 채움"
                 + (" · 자본잠식 빈칸은 그대로(규칙 5)" if left else "") + " |")
    L.append(f"| fin_missing = 1 | – | {int(out['fin_missing'].sum())} | 유동자산 · 유동부채 · 총부채 · 자기자본 · 매출 중 하나라도 빈칸 |")
    L.append(f"| neg_equity = 1 | – | {int(out['neg_equity'].sum())} | 규칙 5 |")
    L.append(f"| oecd_crc '-' | {crc_dash_before} | 0 | 규칙 6: country_risk=0 + crc_unclassified=1 ({int(out['crc_unclassified'].sum())}곳) |")
    L.append(f"| 행 수 | {len(raw)} | {len(out)} | 행 삭제 없음 |\n")

    L.append("## 2. 통화별 바이어 수 (정제 후)\n")
    L.append("| ccy_clean | 바이어 수 | 원천 표기 |")
    L.append("|---|---|---|")
    for k, n in out["ccy_clean"].value_counts().items():
        src = raw.loc[raw["currency"].map(MAP_CCY) == k, "currency"].value_counts()
        L.append(f"| {k} | {n} | " + " · ".join(f"{s} {c}" for s, c in src.items()) + " |")
    L.append("")

    L.append("## 3. 단위 보정 · 잔액 불일치\n")
    L.append("| buyer_id | 통화 | 보정 전 amt_num | 보정 전 USD | 보정 후 amt_num | 보정 후 USD |")
    L.append("|---|---|---|---|---|---|")
    for _, r in unit_rows.iterrows():
        a = out.loc[out["buyer_id"] == r["buyer_id"]].iloc[0]
        L.append(f"| {r['buyer_id']} | {r['ccy_clean']} | {fmt(r['amt_num'])} | {fmt(r['ar_balance_usd'])} | "
                 f"{fmt(a['amt_num'])} | {fmt(a['ar_balance_usd'])} |")
    L.append("")
    L.append("보정 후에도 잔액과 버킷 합이 다른 행(규칙 2: 원천 표기대로 두고 기록):\n")
    L.append("| buyer_id | 통화 | amt_num | 버킷 합 | 차이 |")
    L.append("|---|---|---|---|---|")
    for _, r in mismatch_after.iterrows():
        L.append(f"| {r['buyer_id']} | {r['ccy_clean']} | {fmt(r['amt_num'])} | {fmt(r['bucket_sum'])} | "
                 f"{fmt(r['amt_num'] - r['bucket_sum'])} |")
    L.append("\n> pct_current · pct_ar_31p · pct_91plus의 분모는 버킷 합임. B141처럼 잔액 표기가 반올림된 경우에도 비율 합이 1을 넘지 않게 하려는 것임.\n")

    L.append("## 4. 환율\n")
    L.append("| 통화 | 기준일 원화 환율(1단위) | → USD 계수 | fx_chg_30d | 30일 전(관측일) | 60일 전(관측일) | fx_chg_30d_lag30 |")
    L.append("|---|---|---|---|---|---|---|")
    for k in FX_REF_CCY:
        o30, r30, o60, r60 = lag_info[k]
        L.append(f"| {k} | {krw_per_unit[k]:.4f} | {krw_per_unit[k] / krw_per_unit['USD']:.6f} | {chg30[k]:.4f} | "
                 f"{r30} ({o30.date()}) | {r60} ({o60.date()}) | {lag30[k]:.4f} |")
    L.append(f"\n- 30일 전 = {d30.date()}, 60일 전 = {d60.date()}이고, 그날 값이 없으면 직전 영업일 값을 씀. 엔화는 100엔 단위 환율을 ÷100 해서 씀.\n")

    L.append("## 5. 규칙 문서 밖에서 정한 계산 (사람 결정 2026-12-01)\n")
    L.append("| 열 | 계산 | 분모 0 · 빈칸 |")
    L.append("|---|---|---|")
    L.append("| pct_current | ar_current ÷ 버킷 합 | 잔액 0이면 0 |")
    L.append("| pct_ar_31p | (31~60 + 61~90 + 91+) ÷ 버킷 합 | 잔액 0이면 0 |")
    L.append("| pct_91plus | 91+ ÷ 버킷 합 | 잔액 0이면 0 |")
    L.append("| avg_days_late | avg_days_late_12m | 송장 0건으로 빈칸이면 0 |")
    L.append("| late_ratio | late_invoices_12m ÷ invoices_12m | 송장 0건이면 0 |")
    L.append("| dispute_ratio | dispute_cnt_12m ÷ invoices_12m | 송장 0건이면 0 |")
    L.append("| dpd_trend | avg_dpd_last3m − avg_dpd_prev3m | 빈 쪽은 0으로 보고 계산 |\n")

    L.append("## 6. 결과 점검\n")
    b001 = out.loc[out["buyer_id"] == "B001", "ar_balance_usd"].iloc[0]
    L.append(f"- 행 수 {len(out)} · buyer_id 유일 {out['buyer_id'].is_unique} · 첫 열 `{out.columns[0]}` · 마지막 열 `{out.columns[-1]}`")
    L.append(f"- B001 ar_balance_usd = {fmt(b001)}")
    L.append(f"- 음수 금액: amt_num {int((out['amt_num'] < 0).sum())}건 · ar_balance_usd {int((out['ar_balance_usd'] < 0).sum())}건")
    if len(out_na):
        L.append("- 결과에 남은 빈칸: " + " · ".join(f"{c} {n}" for c, n in out_na.items())
                 + " (자본잠식 debt_to_equity — 규칙 5에 따라 의도한 빈칸)")
    else:
        L.append("- 결과에 남은 빈칸: 없음")
    L.append("- late_30d는 기준일 이후 30일의 결과를 담은 라벨(dictionary: \"피처 계산에 쓰지 않는다\")이라 마지막 열에 두고 피처 계산에는 쓰지 않았음.")

    OUT_REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
