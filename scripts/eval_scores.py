"""news_scored.jsonl 을 정답(d2_news_answer.csv)과 비교한다 — MAE · ±2 이내 비율 · 라벨 일치율.

실행: uv run python scripts/eval_scores.py

계산식 (정답이 있는 news_id 만, n = 정답 건수)
  diff_i      = |pred_i − true_i|
  MAE         = Σ diff_i / n
  ±2 이내 비율 = #(diff_i ≤ 2) / n
  라벨 일치율  = #(label_pred_i == label_true_i) / n
차이 큰 순 정렬: diff 내림차순 → 라벨 불일치 먼저 → news_id 순 (동점일 때 라벨까지 틀린 행을 먼저 본다)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parent.parent
SCORES = REPO / "workbench" / "day2" / "outputs" / "news_scored.jsonl"
ANSWER = REPO / "data" / "checkpoints" / "d2_news_answer.csv"
NEWS = REPO / "data" / "checkpoints" / "d2_news.csv"


def compare() -> tuple[pd.DataFrame, dict]:
    pred = pd.DataFrame(json.loads(l) for l in SCORES.read_text(encoding="utf-8").splitlines() if l.strip())
    ans = pd.read_csv(ANSWER, dtype={"news_id": str})
    news = pd.read_csv(NEWS, dtype=str, keep_default_na=False)[["news_id", "headline", "body_short"]]

    df = ans.merge(pred, on="news_id", how="left", validate="one_to_one")
    missing = df["news_sent_0_10"].isna().sum()
    if missing:
        raise SystemExit(f"정답 {missing}건이 채점 결과에 없음: {df.loc[df['news_sent_0_10'].isna(), 'news_id'].tolist()}")
    df = df.merge(news, on="news_id", how="left")
    df["pred"] = df["news_sent_0_10"].astype(int)
    df["true"] = df["news_sent_0_10_true"].astype(int)
    df["diff"] = (df["pred"] - df["true"]).abs()
    df["label_ok"] = df["label"] == df["label_true"]
    df = df.sort_values(["diff", "label_ok", "news_id"], ascending=[False, True, True]).reset_index(drop=True)

    n = len(df)
    m = {
        "n": n,
        "mae": df["diff"].sum() / n,
        "within2": int((df["diff"] <= 2).sum()),
        "label_ok": int(df["label_ok"].sum()),
        "diff_sum": int(df["diff"].sum()),
    }
    return df, m


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    df, m = compare()
    n = m["n"]
    print(f"n={n}")
    print(f"MAE = {m['diff_sum']}/{n} = {m['mae']:.2f}")
    print(f"±2 이내 = {m['within2']}/{n} = {m['within2'] / n:.0%}")
    print(f"라벨 일치 = {m['label_ok']}/{n} = {m['label_ok'] / n:.0%}")
    print()
    cols = ["news_id", "buyer_id", "pred", "true", "diff", "label", "label_true", "label_ok"]
    print("| " + " | ".join(cols) + " |")
    print("|" + "---|" * len(cols))
    for _, r in df[cols].iterrows():   # tabulate 없이 Markdown 표
        print("| " + " | ".join(str(v) for v in r) + " |")
    print()
    for _, r in df.head(2).iterrows():
        print(f"{r.news_id} | {r.headline} | {r.body_short} | evidence={r.evidence} | note={r.note_ko}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
