"""2일차 끝 특징표 — 정제 바이어표 + 연체 금액 · 누적 DPD + 뉴스 30일 특징.

실행: uv run python scripts/d2_end_features.py

입력
  workbench/day2/outputs/d2_buyers_clean.csv   실습 A 정제 결과(150행, buyer_id … fx_chg_30d_lag30, late_30d)
  data/checkpoints/d2_start.xlsx               buyer_features_raw(ref_date = 2026-08-31 행만) · fx_at_ref(같은 기준일)
  workbench/day2/outputs/news_scored.jsonl     뉴스 점수(news_score_v1) — date 는 기사 날짜
출력
  workbench/day2/outputs/d2_end_features.csv   32열, buyer_id 첫 열 · late_30d 끝 열

계산식
  기준일 REF = 2026-08-31, 창 = (2026-08-01, 2026-08-31]  (08-01 은 빼고 08-31 은 넣는다)
  news_cnt_30d        = 창 안 기사 수
  news_sent_0_10_30d  = 창 안 news_sent_0_10 평균        (기사 0건 → 5)
  news_sent_min_30d   = 창 안 news_sent_0_10 최솟값      (기사 0건 → 5, 평균과 같은 중립값)
  news_risk_30d       = 10 − news_sent_0_10_30d
  no_news_flag        = 1 if news_cnt_30d == 0 else 0
  overdue_usd         = overdue_amount × (KRW per 1 단위 of overdue_ccy) / (KRW per 1 USD)   — REF 환율
                        JPY 는 fx_at_ref 가 100엔 단위(JPY100)라 KRW per 1 JPY = krw_close / 100
  cum_dpd_days        = buyer_features_raw 값 그대로
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parent.parent
OUT_DIR = REPO / "workbench" / "day2" / "outputs"
CLEAN = OUT_DIR / "d2_buyers_clean.csv"
SCORES = OUT_DIR / "news_scored.jsonl"
START = REPO / "data" / "checkpoints" / "d2_start.xlsx"
OUT = OUT_DIR / "d2_end_features.csv"

REF = pd.Timestamp("2026-08-31")
WIN_START = pd.Timestamp("2026-08-01")   # 열린 끝 — 이 날짜는 빼고
NO_NEWS_SENT = 5

NEWS_COLS = ["news_cnt_30d", "news_sent_0_10_30d", "news_sent_min_30d", "news_risk_30d", "no_news_flag"]


def fx_per_unit_krw(fx: pd.DataFrame) -> dict[str, float]:
    """기준일 환율 → {통화: 1 단위당 원화}. JPY100 은 100으로 나눠 JPY 1엔 단위로."""
    f = fx[pd.to_datetime(fx["ref_date"]) == REF]
    rate: dict[str, float] = {}
    for _, r in f.iterrows():
        if r["ccy"] == "JPY100":
            assert "100" in r["unit"], r["unit"]
            rate["JPY"] = r["krw_close"] / 100
        else:
            rate[r["ccy"]] = r["krw_close"]
    assert set(rate) == {"USD", "EUR", "CNY", "JPY"}, rate
    return rate


def overdue_features(xlsx: pd.ExcelFile) -> pd.DataFrame:
    bf = xlsx.parse("buyer_features_raw")
    bf = bf[pd.to_datetime(bf["ref_date"]) == REF].copy()
    assert len(bf) == 150 and not bf["buyer_id"].duplicated().any(), "buyer_features_raw 08-31 행이 150개 · 중복 없음이어야 함"
    rate = fx_per_unit_krw(xlsx.parse("fx_at_ref"))
    unknown = set(bf["overdue_ccy"]) - set(rate)
    assert not unknown, f"환율 없는 통화: {unknown}"
    bf["overdue_usd"] = bf["overdue_amount"] * bf["overdue_ccy"].map(rate) / rate["USD"]
    return bf[["buyer_id", "overdue_usd", "cum_dpd_days"]]


def news_features() -> tuple[pd.DataFrame, pd.DataFrame]:
    news = pd.DataFrame(json.loads(l) for l in SCORES.read_text(encoding="utf-8").splitlines() if l.strip())
    news["date"] = pd.to_datetime(news["date"])
    win = news[(news["date"] > WIN_START) & (news["date"] <= REF)]
    g = win.groupby("buyer_id")["news_sent_0_10"].agg(
        news_cnt_30d="count", news_sent_0_10_30d="mean", news_sent_min_30d="min").reset_index()
    return g, win


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    clean = pd.read_csv(CLEAN)
    assert clean.columns[0] == "buyer_id" and clean.columns[-1] == "late_30d"
    base_cols = list(clean.columns[:-1])            # buyer_id … fx_chg_30d_lag30 (실습 A 열)
    assert base_cols[-1] == "fx_chg_30d_lag30", base_cols[-1]

    xlsx = pd.ExcelFile(START)
    od = overdue_features(xlsx)
    nf, win = news_features()

    df = (clean.merge(od, on="buyer_id", how="left", validate="one_to_one")
               .merge(nf, on="buyer_id", how="left", validate="one_to_one"))
    df["news_cnt_30d"] = df["news_cnt_30d"].fillna(0).astype(int)
    df["no_news_flag"] = (df["news_cnt_30d"] == 0).astype(int)
    df["news_sent_0_10_30d"] = df["news_sent_0_10_30d"].fillna(NO_NEWS_SENT)
    df["news_sent_min_30d"] = df["news_sent_min_30d"].fillna(NO_NEWS_SENT)
    df["news_risk_30d"] = 10 - df["news_sent_0_10_30d"]

    cols = base_cols + ["overdue_usd", "cum_dpd_days"] + NEWS_COLS + ["late_30d"]
    df = df[cols]

    # ---- 검사
    sep = win[win["date"].dt.month == 9]
    assert len(sep) == 0, f"9월 기사가 창에 들어옴: {len(sep)}건"
    assert (win["date"] > REF).sum() == 0, "기준일 뒤 기사가 창에 들어옴"
    assert len(df) == 150, f"행 수 {len(df)} ≠ 150"
    assert not df["buyer_id"].duplicated().any(), "buyer_id 중복"
    assert len(df.columns) == 32, f"열 수 {len(df.columns)} ≠ 32"
    assert df.columns[0] == "buyer_id" and df.columns[-1] == "late_30d"
    assert df[["overdue_usd", "cum_dpd_days"]].notna().all().all(), "연체 열 결측"
    assert df["news_cnt_30d"].sum() == len(win), "뉴스 건수 합 ≠ 창 안 기사 수(바이어 ID 불일치?)"

    df.to_csv(OUT, index=False, encoding="utf-8-sig")

    print(f"저장: {OUT.relative_to(REPO).as_posix()}  {df.shape}")
    print(f"검사 통과: 9월 기사 0건 · 150행 · buyer_id 중복 0 · 32열")
    print(f"창 (2026-08-01, 2026-08-31] 기사 {len(win)}건 · 뉴스 있는 바이어 {int((df.no_news_flag == 0).sum())} · "
          f"없는 바이어 {int(df.no_news_flag.sum())}")
    print(f"overdue_usd > 0 바이어 {int((df.overdue_usd > 0).sum())} · 합계 USD {df.overdue_usd.sum():,.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
