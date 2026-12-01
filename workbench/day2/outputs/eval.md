# 뉴스 점수 평가 — news_score_v1 vs 정답 20건

- 채점 결과: `workbench/day2/outputs/news_scored.jsonl` (100건 중 정답이 있는 20건만 비교)
- 정답: `data/checkpoints/d2_news_answer.csv`
- 계산 코드: `scripts/eval_scores.py` (`uv run python scripts/eval_scores.py`)

## 지표

| 지표 | 계산식 | 값 |
|---|---|---|
| MAE | Σ\|pred − true\| / n = 9 / 20 | **0.45** |
| ±2 이내 비율 | #(\|pred − true\| ≤ 2) / n = 20 / 20 | **100%** |
| 라벨 일치율 | #(label = label_true) / n = 18 / 20 | **90%** |

## 행별 비교

| news_id | buyer_id | 예측 | 정답 | 차이 | 예측 라벨 | 정답 라벨 | 라벨 일치 |
|---|---|---|---|---|---|---|---|
| N01339 | B032 | 4 | 5 | 1 | high | watch | ✗ |
| N01343 | B113 | 4 | 5 | 1 | high | watch | ✗ |
| N01314 | B088 | 4 | 3 | 1 | high | high | ✓ |
| N01321 | B140 | 7 | 8 | 1 | low | low | ✓ |
| N01347 | B077 | 9 | 10 | 1 | low | low | ✓ |
| N01356 | B065 | 7 | 8 | 1 | low | low | ✓ |
| N01360 | B086 | 8 | 9 | 1 | low | low | ✓ |
| N01361 | B002 | 7 | 8 | 1 | low | low | ✓ |
| N01371 | B066 | 4 | 3 | 1 | high | high | ✓ |
| N01295 | B128 | 7 | 7 | 0 | low | low | ✓ |
| N01311 | B013 | 0 | 0 | 0 | severe | severe | ✓ |
| N01312 | B081 | 7 | 7 | 0 | low | low | ✓ |
| N01327 | B053 | 7 | 7 | 0 | low | low | ✓ |
| N01334 | B053 | 5 | 5 | 0 | watch | watch | ✓ |
| N01351 | B134 | 9 | 9 | 0 | low | low | ✓ |
| N01354 | B048 | 0 | 0 | 0 | severe | severe | ✓ |
| N01357 | B018 | 7 | 7 | 0 | low | low | ✓ |
| N01374 | B085 | 2 | 2 | 0 | severe | severe | ✓ |
| N01381 | B141 | 9 | 9 | 0 | low | low | ✓ |
| N01383 | B034 | 7 | 7 | 0 | low | low | ✓ |

## 차이가 가장 큰 2건

최대 차이는 1점이고, 1점 차이가 9건으로 동점임. 동점일 때 라벨까지 틀린 행을 먼저 골랐음(정렬 규칙은 `scripts/eval_scores.py`에 있음).

| news_id | 원문 (d2_news.csv, headline / body_short) | 예측 → 정답 | 이유 |
|---|---|---|---|
| N01339 | "Nilora Water & Wastewater Authority warns margins will narrow on higher input costs" / "Management expects operating margin to fall by about 19 points this year." | 4 high → 5 watch | 마진 19%p 하락 '전망'을 크기 때문에 뚜렷한 부정으로 올렸으나, 규칙상 원가 상승·실적 둔화 '전망'은 앵커 5임 |
| N01343 | "Ralora Kogyo K.K., 분기 매출 12% 감소" / "수요 둔화와 프로젝트 지연이 원인으로 꼽혔다." | 4 high → 5 watch | 실제 매출 감소라 전망보다 무겁게 봤으나, 정답은 감원·대금 지연 같은 지급 신호가 없는 실적 둔화를 5로 둠 |

## 보이는 경향

- **실적 둔화를 과하게 봄**: 감원·대금 지연이 없는 실적 둔화(N01339, N01343)를 4로 깎았는데, 정답은 5임. 그래서 라벨이 high/watch 경계에서 틀렸음.
- **중립 소식을 7로 몰아줌**: 중립·일상 소식에 7을 주는 경향이 있음. 정답은 대학 협력, 대리점 계약, 전시회 같은 소식을 8로 둔 경우가 있음(N01321, N01356, N01361).
- **긍정 소식을 한 칸 낮게 줌**: 긍정 소식도 한 칸 낮게 줬음(N01360 기본계약 8→9, N01347 지급조건 단축 9→10).
- **극단값은 정확함**: 0–2점 severe 3건과 국가·업황 뉴스 5건은 모두 맞았음.
- **v2 후보**: 프롬프트에 "지급 신호(감원·대금 지연·고객 이탈)가 없는 실적 악화는 5" 문장을 넣는 것. 같은 20건으로 다시 평가해서 확인 필요.
