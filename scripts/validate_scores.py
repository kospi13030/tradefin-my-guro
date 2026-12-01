"""news_scored.jsonl 검사 — 채점 결과가 규칙(news_score_v1.md)의 형식을 지키는지 본다.

실행: uv run python scripts/validate_scores.py
      uv run python scripts/validate_scores.py --scores 다른.jsonl --news 다른.csv --n 50

검사 항목
  1. 줄 수가 기대값(기본 100)과 같은가 · 각 줄이 JSON으로 읽히는가
  2. news_sent_0_10 이 0–10 정수인가 (bool · 실수 · 문자열은 위반)
  3. label 이 점수 대역과 맞는가 — 0–2 severe · 3–4 high · 5 watch · 6–10 low
  4. evidence 가 같은 news_id 원문의 headline 또는 body_short 안에 글자 그대로 있는가
     (headline + 공백 + body_short 를 이어 붙인 문자열에서도 찾는다)
  + news_id 가 원문에 있는가 · 중복되지 않는가

위반이 없으면 종료 코드 0, 있으면 1. 채점은 하지 않는다 — 위반 행을 알려 줄 뿐이다.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parent.parent
DEFAULT_SCORES = REPO / "workbench" / "day2" / "outputs" / "news_scored.jsonl"
DEFAULT_NEWS = REPO / "data" / "checkpoints" / "d2_news.csv"

BANDS = (((0, 2), "severe"), ((3, 4), "high"), ((5, 5), "watch"), ((6, 10), "low"))


def band_label(score: int) -> str:
    for (lo, hi), name in BANDS:
        if lo <= score <= hi:
            return name
    raise ValueError(score)


def is_int_0_10(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 10


def validate(scores_path: Path, news_path: Path, expected: int) -> list[str]:
    news = pd.read_csv(news_path, dtype=str, keep_default_na=False).set_index("news_id")
    lines = [ln for ln in scores_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    problems: list[str] = []

    if len(lines) != expected:
        problems.append(f"[줄 수] {len(lines)}줄 — 기대 {expected}줄")

    seen: set[str] = set()
    for i, line in enumerate(lines, 1):
        try:
            row = json.loads(line)
        except json.JSONDecodeError as e:
            problems.append(f"{i}행 [JSON] 읽을 수 없음: {e}")
            continue
        nid = row.get("news_id", "?")
        tag = f"{i}행 {nid}"

        if nid in seen:
            problems.append(f"{tag} [중복] news_id 가 이미 나왔음")
        seen.add(nid)

        score = row.get("news_sent_0_10")
        if not is_int_0_10(score):
            problems.append(f"{tag} [점수] 0–10 정수가 아님: {score!r}")
        else:
            want = band_label(score)
            if row.get("label") != want:
                problems.append(f"{tag} [라벨] 점수 {score} → {want} 이어야 하는데 {row.get('label')!r}")

        if nid not in news.index:
            problems.append(f"{tag} [원문] d2_news.csv 에 없는 news_id")
            continue
        src = news.loc[nid]
        ev = row.get("evidence")
        hl, body = src["headline"], src["body_short"]
        if not isinstance(ev, str) or not ev.strip():
            problems.append(f"{tag} [근거] evidence 가 비었음")
        elif not (ev in hl or ev in body or ev in f"{hl} {body}"):
            problems.append(f"{tag} [근거] 원문에 그대로 없음: {ev!r}")

    return problems


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="news_scored.jsonl 형식 검사")
    ap.add_argument("--scores", type=Path, default=DEFAULT_SCORES)
    ap.add_argument("--news", type=Path, default=DEFAULT_NEWS)
    ap.add_argument("--n", type=int, default=100, help="기대 줄 수")
    a = ap.parse_args()

    problems = validate(a.scores, a.news, a.n)
    if problems:
        print(f"위반 {len(problems)}건")
        for p in problems:
            print("  " + p)
        return 1
    print(f"위반 없음 — {a.n}줄 · 점수 0–10 정수 · 라벨 대역 일치 · evidence 원문 그대로")
    return 0


if __name__ == "__main__":
    sys.exit(main())
