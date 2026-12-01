# d2_start.xlsx · buyers 시트 진단 (2일차)

- 대상: `data/checkpoints/d2_start.xlsx` → `buyers` 시트 (150행 × 28열)
- 방법: `pd.read_excel(..., dtype=object)`로 셀마다 Python 타입을 그대로 읽어 셈. 원본은 고치지 않음.
- 코드: `scripts/d2_diagnose_buyers.py` (실행: `uv run python scripts/d2_diagnose_buyers.py`)
- 이 문서는 **진단만** 함. 정제(고치기)는 따로 함.

## 1. 열별 진단표

| 열 | 실제 타입(셀 기준) | 결측 | 표기 종류 | 의심 값 |
|---|---|---|---|---|
| buyer_id | str 150 | 0 | B001~B150, 중복 없음 | 없음 |
| country_code | str | 0 | ISO3 20종 | 없음 |
| region | str | 0 | 6종, 국가와 1:1로 맞음 | 없음 |
| payment_method | str | 0 | OA 88 · DA 24 · TT_ADV 12 · LC_SIGHT 10 · TT_SPLIT_30_70 8 · DP 4 · LC_USANCE 4 | 없음(코드 표준화돼 있음) |
| oecd_crc | int 93 + str 57 | NaN 0, **'-' 57** | 2 · 3 · 4 · 5 · 6, '-' | '-'는 DEU · GBR · JPN · NLD · POL · USA에만 있음. 고소득 OECD라 CRC 미분류로 보임(**확인 필요**). 한 열에 int와 str이 섞임 |
| currency | str | 0 | **9종**: USD 81 · US$ 15 · usd 14 / EUR 18 · euro 5 / JPY 8 · yen 2 / CNY 5 · RMB 2 | 실제 통화는 4종인데 표기가 9종. 국가와 통화는 서로 맞음 |
| ar_balance | int 140 · str 9 · float 1 | 0 | 숫자, 천 단위 콤마, 통화코드 앞뒤 붙음, 앞뒤 공백, 'k' 단위 | `'CNY 317,000'`(B009) · `'155,200 CNY'`(B043) · `'EUR 143,620'`(B086) · `'7,680'`(B015) · `'200,520'`(B034) · `'2,200'`(B083) · `' 195900 '`(B005) · `' 1458000 '`(B114) · `'47.0k'`(B141) · **8,320,000(B072)** |
| ar_current | int 148 · str 2 | 0 | 콤마 문자열 | `'51,970'`(B076) · `'7,980'`(B091) |
| ar_1_30 | int 148 · str 2 | 0 | 콤마 문자열 | `'6,850'`(B008) · `'8,320'`(B072) |
| ar_31_60 | int 149 · float 1 | 0 | 소수점 1건 | 21007.68(B029). 센트 단위라 오류는 아님 |
| ar_61_90 | int | 0 | 0 아닌 값 1건 | 없음 |
| ar_91p | int | 0 | 0 아닌 값 4건 | 없음 |
| max_dpd | int | 0 | 0~351 | 73곳이 avg_days_late_12m > max_dpd. 둘이 보는 기간 · 대상이 다른 것으로 보임(아래 2절) |
| avg_days_late_12m | int + float | 11 | 0~304 | 결측 11건이 모두 invoices_12m = 0 → 구조적 결측. 304(B147) · 275(B083) · 233(B044)는 송장 1건짜리 장기 연체 |
| invoices_12m | int | 0 | 0~72 | 0인 바이어 11곳 |
| late_invoices_12m | int | 0 | 0~15 | late > invoices 사례 없음 |
| dispute_cnt_12m | int | 0 | 0~10 | 없음 |
| avg_dpd_last3m | int + float | 33 | 0~58 | 최근 3개월 송장이 없어 비었을 것으로 추정(**확인 필요**) |
| avg_dpd_prev3m | int + float | 42 | 0~129.5 | 같은 사유로 추정(**확인 필요**) |
| current_assets | int | 18 | | 재무 7열이 **모두 빈 바이어 18곳** |
| current_liabilities | int | 39 | | 일부 결측 |
| total_liabilities | int | 18 | | |
| equity | int | 34 | 음수 2건 | B013(-15,126,000) · B048(-37,662,000) 자본잠식. 오류보다 위험 신호 |
| accounts_receivable | int | 39 | | AR > 유동자산 사례 없음 |
| revenue | int | 18 | | |
| operating_income | int | 37 | 음수 19건 | 적자 기업. 오류 아님 |
| credit_limit_usd | int | 0 | 1만~25만, 1만 단위 | 단위 USD. ar_*는 현지통화가 섞여 있어 그대로 비교 불가 |
| late_30d | int | 0 | 0: 137 · 1: 13 | 정의 **확인 필요** (아래 2절) |

재무 7열(current_assets ~ operating_income)은 바이어 단위로 보면 7열이 모두 빈 곳 18곳, 일부만 빈 곳 54곳임.
모두 빈 18곳: B006 · B016 · B023 · B026 · B027 · B036 · B047 · B055 · B058 · B060 · B067 · B069 · B081 · B093 · B096 · B099 · B103 · B135

## 2. 열 간 정합성

### 2-1. ar_balance = 버킷 5개 합 (ar_current + ar_1_30 + ar_31_60 + ar_61_90 + ar_91p)

문자열을 진단용으로만 숫자로 바꾼 뒤 비교함(콤마 · 공백 · 통화코드 제거, 'k'는 ×1000).

| buyer_id | 통화 | ar_balance | 버킷 합 | 차이 | 판단 |
|---|---|---|---|---|---|
| B072 | euro | 8,320,000 | 8,320 | 8,311,680 | 1,000배 단위 오류 의심 |
| B141 | EUR | `'47.0k'` = 47,000 | 47,030 | -30 | 'k' 표기에서 30이 반올림으로 빠짐 |

나머지 148행은 일치함.

### 2-2. 연체 지표끼리

| 점검 | 결과 | 판단 |
|---|---|---|
| avg_days_late_12m > max_dpd | 73곳 (B110: 87 대 0 등) | 한 행만의 오류가 아니라 정의 차이로 보임. max_dpd는 기준일의 미결제 잔액 기준, avg_days_late_12m은 12개월 동안 결제된 송장 기준일 가능성. **확인 필요** |
| late_30d = 1 이고 max_dpd ≤ 3 | B008 · B087 | late_30d가 과거 실적이 아니라 미래 시점 라벨(타깃)일 가능성 |
| late_30d = 0 이고 max_dpd > 30 | B044 · B049 · B071 · B075 · B083 · B134 · B147 | 같은 이유. 라벨이라면 피처로 쓸 때 누수(leakage) 주의 |
| late_invoices_12m > invoices_12m | 없음 | 정상 |

### 2-3. 국가와 다른 열

| 점검 | 결과 |
|---|---|
| 국가 ↔ region | 1:1로 맞음 |
| 국가 ↔ currency | 맞음 (예: CHN → CNY/RMB/USD, JPN → JPY/yen, 유로권 → EUR/euro) |
| 국가 ↔ oecd_crc | 국가마다 값 하나. '-'는 고소득 OECD 6개국에만 있음 |

## 3. 정제 때 다룰 것 (이번에는 실행 안 함)

| # | 항목 | 대상 | 비고 |
|---|---|---|---|
| 1 | 통화 표기 9종을 4종으로 | currency | US$/usd → USD, euro → EUR, yen → JPY, RMB → CNY. 같은 파일에 `map_ccy` 시트가 있음 |
| 2 | 문자열 금액 13셀을 숫자로 | ar_balance 9 · ar_current 2 · ar_1_30 2 | 콤마 · 공백 · 통화코드 · 'k' 제거 후 버킷 합으로 검증 |
| 3 | 금액 불일치 2건 | B072 · B141 | 버킷 합을 기준으로 할지 사람이 판단 |
| 4 | '-' 의미 결정 | oecd_crc | 결측으로 볼지 '미분류'라는 범주로 볼지 |
| 5 | 결측 성격 구분 | 연체 지표 · 재무 7열 | 구조적 결측(송장 0건) / 재무 미제출(18곳) / 일부 누락(54곳) |
| 6 | 연체 지표 정의 확인 | max_dpd · avg_days_late_12m | 73곳이 평균 > 최대 |
| 7 | 통화 단위 맞추기 | ar_* ↔ credit_limit_usd | 같은 파일 `fx_at_ref` 시트로 USD 환산 |
| 8 | late_30d 정의 확인 | late_30d | 타깃이라면 피처에서 뺌 |
