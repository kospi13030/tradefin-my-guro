# Halden Industrial Supplies Ltd. (가상) — 대금 지급 위험 신호 점검

- 원문: `data/day1/reports/halden_fictional_annual_report.md` (가상 교육용 연차보고서, FY2026 = 2025-07-01 ~ 2026-06-30)
- 관점: 수출기업 신용관리 분석가. 이 바이어에게 60일 O/A로 수출 중임. **결정은 사람이 함.**
- 작성일: 2026-11-30 (보고서 승인일 2026-09-24 이후 2개월 경과 — 그 뒤 변화는 '확인 필요')
- 숫자 계산 코드: `scripts/d1_halden_ratios.py` (`uv run python scripts/d1_halden_ratios.py`)

## 1. 체크리스트 8개 유형 점검

| # | 유형 | 판정 | 심각도 |
|---|---|---|:---:|
| 1 | 계속기업 불확실성 | 있음 — 감사인·이사회 모두 '중요한 불확실성' 명시 | 상 |
| 2 | 유동성 부족 | 있음 — 현금 −60%, 당좌비율 0.73배, 최소 여유한도 £0.9m | 상 |
| 3 | 차입 약정 위반 | 있음 — 2026-03-31 레버리지 약정 위반, 면제(waiver) 받음 | 상 |
| 4 | 차입 만기 | 있음 — RCF 2027-03-31 만기, 갱신 미합의, 전액 유동부채 | 상 |
| 5 | 매출 감소·영업손실 | 있음 — 매출 −7.0%, 영업손실 £0.9m | 중 |
| 6 | 자본잠식 | **명시되지 않음** — 자본 £21.1m > 자본금 £2.0m (10.6배), 잠식 아님 | — |
| 7 | 결제조건 변경 | 있음 — 공급사 결제기간 60→90일, L/C→O/A 전환, SCF 한도 축소 | 상 |
| 8 | 구조조정 | **명시되지 않음** — "decisive action on costs" 언급만 있고 인력·사업 구조조정 내용 없음 | — |

## 2. 위험 신호 표

| # | 신호 | 원문 인용 | 위치 | 심각도 |
|---|---|---|---|:---:|
| 1 | 계속기업 중요한 불확실성(감사의견) | "these events or conditions, along with the other matters set out in note 2, indicate that a material uncertainty exists that may cast significant doubt on the Company's ability to continue as a going concern." | [H5] p.14 | 상 |
| 1 | 하방 시나리오(매출 −5%)에서 약정 미달 | "In a reasonably possible downside scenario, in which revenue is 5% below the base case, the Company would not meet the minimum EBITDA covenant at 31 December 2026 and would require a further waiver from the bank." | [H8] 주석 2, p.21 | 상 |
| 1 | 계속기업 전제가 '공급사 결제조건 유지'에 의존 | "The forecasts assume that the revolving credit facility, which expires on 31 March 2027, is renewed on similar terms, that the Company meets the minimum EBITDA covenant at 31 December 2026 and that current supplier payment terms are maintained." | [H8] 주석 2, p.21 | 상 |
| 2 | 최소 여유한도 £0.9m (2026년 11월 = 지금) | "In the base case the Company operates within its facilities, with minimum headroom of £0.9 million in November 2026." | [H8] 주석 2, p.21 | 상 |
| 2 | 공급망금융(SCF) 한도 £10.0m → £3.0m 축소 (사용액 £7.6m) | "Following its annual review, the bank reduced the programme limit from £10.0 million to £3.0 million with effect from 1 August 2026." | [H8] 주석 16, p.31 | 상 |
| 2 | 현금 감소 (£2.86m → £1.14m, −60.1%) | 재무상태표 "Cash and cash equivalents \| 1,140 \| 2,860" | [H7] p.19 | 중 |
| 3 | 레버리지 약정 위반 | "At the 31 March 2026 quarterly test date the Company did not meet its leverage covenant." | [H3] p.5 | 상 |
| 3 | 면제 조건: 한도 축소·금리 인상·EBITDA 약정 | "(i) the facility limit was reduced from £15.0 million to £11.0 million; (ii) the margin increased from 2.25% to 3.75% over SONIA; (iii) until the facility is refinanced, the leverage covenant is replaced by a minimum EBITDA covenant of £2.5 million for the twelve months to 31 December 2026" | [H8] 주석 15, p.30 | 상 |
| 4 | RCF 만기 2027-03-31, 갱신 조건 미합의 | "Discussions on a renewal have commenced, but no terms had been agreed at the date of approval of these financial statements." | [H8] 주석 15, p.30 | 상 |
| 4 | 차입금 전액 유동부채로 재분류 | "Accordingly, the amount drawn of £8.4 million is presented within current liabilities (2025: £9.0 million, within non-current liabilities)." | [H8] 주석 15, p.30 | 상 |
| 4 | 은행이 전 자산에 담보 설정 (무담보 채권자인 우리는 후순위) | "is secured by a fixed and floating charge over all of the Company's assets." | [H8] 주석 15, p.30 | 중 |
| 5 | 매출 감소·영업손실 | "Revenue was £86.4 million (2025: £93.0 million), a decrease of 7.0%" / "we reported an operating loss of £0.9 million (2025: operating profit of £3.5 million)." | [H1] p.3 | 중 |
| 5 | 매출총이익률 하락 (원가 = 달러 매입) | "Gross margin was 20.4% (2025: 23.0%), reflecting price competition and the higher cost of US dollar-denominated purchases." | [H1] p.3 | 중 |
| 7 | 아시아 공급사 결제기간 연장 + L/C → O/A 전환 | "extending standard payment terms from 60 to 90 days from the bill of lading date and replacing documentary letters of credit with open account terms for suppliers representing approximately 35% of our purchases." | [H3] p.5 | 상 |
| 7 | 매입채무 회전일 62 → 88일 | "Creditor days increased to 88 (2025: 62)." | [H3] p.5 | 중 |
| 7 | SCF 조기지급을 전제로 공급사가 기간 연장에 동의 | "Certain suppliers agreed to extended payment terms on the basis that early payment would be available under the programme." | [H8] 주석 16, p.31 | 상 |
| 7 | 최대 고객에게 90일 조건 허용 → 매출채권 증가 | "mainly reflecting the move of our largest customer to 90-day payment terms from January 2026" | [H3] p.5 | 중 |
| 기타 | 60일 초과 연체 채권 £0.9m → £2.6m | "Trade receivables more than 60 days past due were £2.6 million (2025: £0.9 million)." | [H8] 주석 13, p.28 | 중 |
| 기타 | 고객 집중도 상승 (최대 31%, 상위3 52%) | "Our largest customer accounted for 31% of revenue (2025: 24%) and our three largest customers for 52% (2025: 44%)." | [H4] p.7 | 중 |

> CEO 리뷰는 최대 고객 매입 20% 증가를 "strengthened our relationship"이라고 긍정적으로 씀([H1]). 같은 고객이 90일 조건으로 옮겨 매출채권이 늘었으므로([H3]) 실제로는 집중도·회수기간 위험이 같이 커진 것임.

## 3. 안심 요소 표

| 안심 요소 | 원문 인용 | 위치 | 한계 |
|---|---|---|---|
| 모회사 £4.0m 증자 (현금 입금 완료) | "On 5 September 2026, Altmoor Holdings Ltd, the Company's parent company, subscribed £4.0 million in cash for 4,000,000 new ordinary shares of £1 each. The proceeds were received on that date and will be used for working capital." | [H8] 주석 24, p.34 | SCF 한도 초과분 £4.6m(7.6 − 3.0)보다 작음. 1회성이며 추가 지원 약속은 없음 |
| 은행이 약정 위반 면제 | "On 12 May 2026 the bank agreed to waive the covenant breach for the March and June 2026 test dates" | [H3] p.5 | 한도 축소·금리 인상 등 조건부. 12월 EBITDA 약정은 별도 |
| 감사의견 적정(비변형) | "Our opinion is not modified in respect of this matter." | [H5] p.14 | 계속기업 불확실성 강조사항은 그대로 붙어 있음 |
| 매출채권 91% 신용보험 부보, 청구 0건 | "91% of gross trade receivables (2025: 89%) were covered by trade credit insurance with Arcbridge Credit Insurance Ltd. No claims were made under the policy during the year" | [H8] 주석 13, p.28 | Halden이 자기 고객 부도에 대비한 보험임. 우리(수출자)의 대금을 보호하지 않음 |
| 이사회는 RCF 갱신을 합리적으로 기대 | "The directors nevertheless have a reasonable expectation that the facility will be renewed" | [H8] 주석 2, p.21 | 경영진 판단일 뿐, 은행 합의 아님 |
| 자본잠식 아님 | 재무상태표 "Total equity \| 21,110 \| 22,880", "Share capital \| 2,000 \| 2,000" | [H7] p.19 | 자기자본비율 41.9% → 38.3%로 하락 중 |
| 배당 금지 (현금 유출 차단) | "(iv) no dividends may be paid until the facility is refinanced." | [H8] 주석 15, p.30 | 은행 보호 장치임. 우리에게는 간접 효과만 있음 |

## 4. 핵심 숫자 (계산식 포함)

| 지표 | 계산식 | FY2026 | FY2025 |
|---|---|---:|---:|
| 매출 증감률(%) | (86,420 / 92,950 − 1) × 100 | −7.0 | — |
| 매출총이익률(%) | 매출총이익 / 매출 × 100 | 20.4 | 23.0 |
| 영업이익률(%) | 영업손익 / 매출 × 100 | −1.1 | 3.8 |
| 유동비율(배) | 유동자산 / 유동부채 | 1.40 | 2.37 |
| 당좌비율(배) | (유동자산 − 재고) / 유동부채 | 0.73 | 1.16 |
| 현금비율(%) | 현금 / 유동부채 × 100 | 3.9 | 17.4 |
| 부채비율(%) | 총부채 / 자본 × 100 | 161.4 | 138.9 |
| 자본/자본금(배) | 자본 / 자본금 (1 미만 = 자본잠식) | 10.6 | 11.4 |
| 순차입금/EBITDA(배) | 순차입금(리스 제외) / EBITDA (약정 한도 3.0배) | 6.5 | 1.1 |
| EBITDA/금융비용(배) | EBITDA / 금융비용 | 0.89 | 5.61 |
| EBITDA 약정 달성률(%) | FY26 EBITDA 1.1 / 약정 2.5 | 44 | — |
| RCF 미사용 한도(£m) | 새 한도 11.0 − 인출 8.4 | 2.6 | — |
| SCF 한도 초과분(£m) | 사용 7.6 − 새 한도 3.0 | 4.6 | — |
| SCF / 매입채무(%) | 7.6 / 16.58 | 45.8 | — |
| 60일 초과 연체 / 매출채권(%) | 연체 / 매출채권 | 13.9 | 6.0 |
| 증자 − SCF 초과분(£m) | 4.0 − 4.6 | −0.6 | — |

- EBITDA 약정(£2.5m)은 2026-12-31까지 12개월 기준이고, 보고된 FY2026 EBITDA(£1.1m)는 6월 말까지 12개월 기준임. 하반기 실적은 공개되지 않아 달성 여부는 **확인 필요**.
- SCF 한도 축소분이 실제로 얼마나 조기 지급 압력이 되는지(공급사가 조건을 되돌렸는지)는 보고서에 없음 → **확인 필요**.

## 5. 우리 O/A 60일 일정과 겹치는 날짜

| 날짜 | 사건 | 우리 채권에 미치는 영향 |
|---|---|---|
| 2026-11 (지금) | 기본 시나리오 최소 여유한도 £0.9m | 지금 선적분이 지급될 시점의 유동성이 가장 빠듯함 |
| 2026-12-31 | 최소 EBITDA £2.5m 약정 테스트 | 미달 시 추가 waiver 필요. 11~12월 선적분 만기(1~2월)와 겹침 |
| 2027-03-31 | RCF 만기 (£8.4m 인출) | 1월 말 이후 선적분 만기가 이 날짜 근처에 몰림 |

## 6. 세 줄 요약

1. 감사인이 계속기업 중요한 불확실성을 명시했고, 은행 약정 위반·한도 축소·2027-03-31 RCF 만기 미갱신이 겹쳐 차입 쪽 위험이 '상'임.
2. 유동성은 우리 같은 아시아 공급사의 외상(60→90일, L/C→O/A)과 SCF에 기대고 있는데, SCF 한도가 £10.0m → £3.0m로 줄어 £4.0m 증자를 웃도는 £4.6m의 압력이 생김.
3. 자본잠식·구조조정은 명시되지 않았고 모회사 증자·Halden 자체 신용보험은 안심 요소지만 우리 대금을 직접 보호하지 않음 → 외상 한도·기간·보험(예: 수출신용보험) 조정 여부는 사람이 판단할 것.
