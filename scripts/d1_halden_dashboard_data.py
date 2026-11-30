"""1일차 A-2: Halden(가상) 위험 신호 대시보드용 데이터 파일 생성.

원본: data/day1/reports/halden_fictional_annual_report.md (원본은 읽기만 함)
분석 결과: workbench/day1/outputs/d1_signals_halden.md
출력: workbench/day1/outputs/halden_dashboard/*.json  ({rows, meta})
실행: uv run python scripts/d1_halden_dashboard_data.py
"""
import json
from pathlib import Path

SRC = "data/day1/reports/halden_fictional_annual_report.md"
OUT = Path("workbench/day1/outputs/halden_dashboard")
CODE = Path(__file__).read_text(encoding="utf-8")

# ---- 원문 숫자 ([H6] [H7] £'000, [H2] [H8] £m) ----
rev26, rev25 = 86_420, 92_950
gp26, gp25 = 17_630, 21_380
op26, op25 = -920, 3_500
fin26, fin25 = 1_240, 980
inv26, inv25 = 19_450, 19_860
tr26, tr25 = 18_700, 14_940
cash26, cash25 = 1_140, 2_860
ca26, ca25 = 40_500, 39_000
cl26, cl25 = 28_920, 16_450
tl26, tl25 = 34_070, 31_770
eq26, eq25 = 21_110, 22_880
share_cap = 2_000
tp26 = 16_580
ebitda26, ebitda25 = 1.1, 5.5
nd26, nd25 = 7.2, 6.1
od26, od25 = 2.6, 0.9
scf_used, scf_new = 7.6, 3.0
limit_new, drawn = 11.0, 8.4
covenant_ebitda, covenant_lev = 2.5, 3.0
injection = 4.0


def r(x, n=2):
    return round(x, n)


ratios = [
    # key, 지표, 계산식, 단위, FY2026, FY2025, 좋은 방향, 그룹
    ("cash", "현금", "재무상태표 현금", "£m", r(cash26 / 1000), r(cash25 / 1000), "up", "유동성"),
    ("quick", "당좌비율", "(유동자산 − 재고) / 유동부채", "배", r((ca26 - inv26) / cl26), r((ca25 - inv25) / cl25), "up", "유동성"),
    ("current", "유동비율", "유동자산 / 유동부채", "배", r(ca26 / cl26), r(ca25 / cl25), "up", "유동성"),
    ("cashratio", "현금비율", "현금 / 유동부채 × 100", "%", r(cash26 / cl26 * 100, 1), r(cash25 / cl25 * 100, 1), "up", "유동성"),
    ("lev", "순차입금/EBITDA", "순차입금(리스 제외) / EBITDA, 약정 한도 3.0배", "배", r(nd26 / ebitda26, 1), r(nd25 / ebitda25, 1), "down", "차입"),
    ("icr", "EBITDA/금융비용", "EBITDA / 금융비용", "배", r(ebitda26 * 1000 / fin26), r(ebitda25 * 1000 / fin25), "up", "차입"),
    ("ebitda", "EBITDA", "KPI [H2]", "£m", ebitda26, ebitda25, "up", "수익성"),
    ("opm", "영업이익률", "영업손익 / 매출 × 100", "%", r(op26 / rev26 * 100, 1), r(op25 / rev25 * 100, 1), "up", "수익성"),
    ("gpm", "매출총이익률", "매출총이익 / 매출 × 100", "%", r(gp26 / rev26 * 100, 1), r(gp25 / rev25 * 100, 1), "up", "수익성"),
    ("rev", "매출", "손익계산서 매출", "£m", r(rev26 / 1000, 1), r(rev25 / 1000, 1), "up", "수익성"),
    ("debt", "부채비율", "총부채 / 자본 × 100", "%", r(tl26 / eq26 * 100, 1), r(tl25 / eq25 * 100, 1), "down", "자본"),
    ("eqcap", "자본/자본금", "자본 / 자본금 2.0 (1 미만 = 자본잠식)", "배", r(eq26 / share_cap, 1), r(eq25 / share_cap, 1), "up", "자본"),
    ("overdue", "60일 초과 연체", "주석 13", "£m", od26, od25, "down", "채권·채무"),
    ("overdue_pct", "연체 / 매출채권", "60일 초과 연체 / 매출채권 × 100", "%", r(od26 / (tr26 / 1000) * 100, 1), r(od25 / (tr25 / 1000) * 100, 1), "down", "채권·채무"),
    ("ddays", "매출채권 회전일", "KPI [H2]", "일", 79, 59, "down", "채권·채무"),
    ("cdays", "매입채무 회전일", "KPI [H2] (우리 대금이 늦게 나간다는 뜻)", "일", 88, 62, "down", "채권·채무"),
    ("ebitda_cov", "EBITDA 약정 달성률", "FY26 EBITDA 1.1 / 약정 2.5 × 100 (약정 기간은 2026-12까지 12개월)", "%", r(ebitda26 / covenant_ebitda * 100, 0), None, "up", "차입"),
    ("headroom", "RCF 미사용 한도", "새 한도 11.0 − 인출 8.4 (6/30 기준)", "£m", r(limit_new - drawn, 1), None, "up", "차입"),
    ("scf_gap", "SCF 한도 초과분", "SCF 사용 7.6 − 새 한도 3.0 (8/1부터)", "£m", r(scf_used - scf_new, 1), None, "down", "유동성"),
    ("scf_share", "SCF / 매입채무", "SCF 7.6 / 매입채무 16.58 × 100", "%", r(scf_used / (tp26 / 1000) * 100, 1), None, "down", "유동성"),
    ("inject", "모회사 증자", "주석 24 (2026-09-05 입금)", "£m", injection, None, "up", "자본"),
    ("net_inject", "증자 − SCF 초과분", "4.0 − 4.6", "£m", r(injection - (scf_used - scf_new), 1), None, "up", "유동성"),
]
ratio_rows = [dict(zip(["key", "metric", "formula", "unit", "fy2026", "fy2025", "better", "group"], x)) for x in ratios]

checklist = [
    (1, "계속기업 불확실성", "있음", "상", "감사인·이사회 모두 '중요한 불확실성' 명시. 하방 시나리오에서 약정 미달"),
    (2, "유동성 부족", "있음", "상", "현금 −60%, 당좌비율 0.73배, 11월 최소 여유한도 £0.9m, SCF 한도 축소"),
    (3, "차입 약정 위반", "있음", "상", "2026-03-31 레버리지 약정 위반 → waiver. 12월 EBITDA £2.5m 테스트 남음"),
    (4, "차입 만기", "있음", "상", "RCF £8.4m 2027-03-31 만기, 갱신 미합의, 전액 유동부채"),
    (5, "매출 감소·영업손실", "있음", "중", "매출 −7.0%, 영업손실 £0.9m, 매출총이익률 23.0% → 20.4%"),
    (6, "자본잠식", "명시되지 않음", "—", "자본 £21.1m > 자본금 £2.0m (10.6배). 잠식 아님"),
    (7, "결제조건 변경", "있음", "상", "공급사 60→90일, L/C→O/A(매입 35%), SCF £10.0m→£3.0m, 고객은 90일로"),
    (8, "구조조정", "명시되지 않음", "—", "\"decisive action on costs\" 언급뿐. 관리비는 오히려 증가"),
]
check_rows = [dict(zip(["no", "type", "verdict", "severity", "note"], x)) for x in checklist]

signals = [
    ("계속기업 불확실성", "계속기업 중요한 불확실성(감사의견)", "these events or conditions, along with the other matters set out in note 2, indicate that a material uncertainty exists that may cast significant doubt on the Company's ability to continue as a going concern.", "[H5] p.14", "상"),
    ("계속기업 불확실성", "하방 시나리오(매출 −5%)에서 약정 미달", "In a reasonably possible downside scenario, in which revenue is 5% below the base case, the Company would not meet the minimum EBITDA covenant at 31 December 2026 and would require a further waiver from the bank.", "[H8] 주석 2, p.21", "상"),
    ("계속기업 불확실성", "계속기업 전제가 공급사 결제조건 유지에 의존", "The forecasts assume that the revolving credit facility, which expires on 31 March 2027, is renewed on similar terms, that the Company meets the minimum EBITDA covenant at 31 December 2026 and that current supplier payment terms are maintained.", "[H8] 주석 2, p.21", "상"),
    ("유동성 부족", "최소 여유한도 £0.9m (2026년 11월)", "In the base case the Company operates within its facilities, with minimum headroom of £0.9 million in November 2026.", "[H8] 주석 2, p.21", "상"),
    ("유동성 부족", "SCF 한도 £10.0m → £3.0m (사용 £7.6m)", "Following its annual review, the bank reduced the programme limit from £10.0 million to £3.0 million with effect from 1 August 2026.", "[H8] 주석 16, p.31", "상"),
    ("유동성 부족", "현금 £2.86m → £1.14m", "Cash and cash equivalents | 1,140 | 2,860", "[H7] p.19", "중"),
    ("차입 약정 위반", "레버리지 약정 위반", "At the 31 March 2026 quarterly test date the Company did not meet its leverage covenant.", "[H3] p.5", "상"),
    ("차입 약정 위반", "waiver 조건: 한도 축소·금리 인상·EBITDA 약정", "(i) the facility limit was reduced from £15.0 million to £11.0 million; (ii) the margin increased from 2.25% to 3.75% over SONIA; (iii) until the facility is refinanced, the leverage covenant is replaced by a minimum EBITDA covenant of £2.5 million for the twelve months to 31 December 2026", "[H8] 주석 15, p.30", "상"),
    ("차입 만기", "RCF 만기 2027-03-31, 갱신 미합의", "Discussions on a renewal have commenced, but no terms had been agreed at the date of approval of these financial statements.", "[H8] 주석 15, p.30", "상"),
    ("차입 만기", "차입금 전액 유동부채로 재분류", "Accordingly, the amount drawn of £8.4 million is presented within current liabilities (2025: £9.0 million, within non-current liabilities).", "[H8] 주석 15, p.30", "상"),
    ("차입 만기", "은행이 전 자산 담보 → 무담보 채권자는 후순위", "is secured by a fixed and floating charge over all of the Company's assets.", "[H8] 주석 15, p.30", "중"),
    ("매출 감소·영업손실", "매출 −7.0%, 영업손실 £0.9m", "Revenue was £86.4 million (2025: £93.0 million), a decrease of 7.0% … we reported an operating loss of £0.9 million (2025: operating profit of £3.5 million).", "[H1] p.3", "중"),
    ("매출 감소·영업손실", "매출총이익률 하락 (달러 매입 원가)", "Gross margin was 20.4% (2025: 23.0%), reflecting price competition and the higher cost of US dollar-denominated purchases.", "[H1] p.3", "중"),
    ("결제조건 변경", "공급사 60→90일 연장 + L/C → O/A 전환", "extending standard payment terms from 60 to 90 days from the bill of lading date and replacing documentary letters of credit with open account terms for suppliers representing approximately 35% of our purchases.", "[H3] p.5", "상"),
    ("결제조건 변경", "SCF 조기지급 전제로 공급사가 기간 연장 동의", "Certain suppliers agreed to extended payment terms on the basis that early payment would be available under the programme.", "[H8] 주석 16, p.31", "상"),
    ("결제조건 변경", "매입채무 회전일 62 → 88일", "Creditor days increased to 88 (2025: 62).", "[H3] p.5", "중"),
    ("결제조건 변경", "최대 고객에게 90일 조건 허용", "mainly reflecting the move of our largest customer to 90-day payment terms from January 2026", "[H3] p.5", "중"),
    ("기타", "60일 초과 연체 £0.9m → £2.6m", "Trade receivables more than 60 days past due were £2.6 million (2025: £0.9 million).", "[H8] 주석 13, p.28", "중"),
    ("기타", "고객 집중도 상승 (최대 31%, 상위3 52%)", "Our largest customer accounted for 31% of revenue (2025: 24%) and our three largest customers for 52% (2025: 44%).", "[H4] p.7", "중"),
]
signal_rows = [dict(zip(["type", "signal", "quote", "loc", "severity"], x), id=f"S{i + 1:02d}") for i, x in enumerate(signals)]

reassure = [
    ("모회사 £4.0m 증자", "On 5 September 2026, Altmoor Holdings Ltd, the Company's parent company, subscribed £4.0 million in cash for 4,000,000 new ordinary shares of £1 each.", "[H8] 주석 24, p.34", "SCF 한도 초과분 £4.6m보다 작음. 1회성, 추가 지원 약속 없음"),
    ("은행 waiver", "On 12 May 2026 the bank agreed to waive the covenant breach for the March and June 2026 test dates", "[H3] p.5", "한도 축소·금리 인상 조건부. 12월 테스트는 별도"),
    ("감사의견 적정(비변형)", "Our opinion is not modified in respect of this matter.", "[H5] p.14", "계속기업 불확실성 강조는 그대로 붙어 있음"),
    ("매출채권 91% 신용보험", "91% of gross trade receivables (2025: 89%) were covered by trade credit insurance with Arcbridge Credit Insurance Ltd.", "[H8] 주석 13, p.28", "Halden의 고객 위험을 막는 보험. 우리 대금은 보호하지 않음"),
    ("이사회는 RCF 갱신 기대", "The directors nevertheless have a reasonable expectation that the facility will be renewed", "[H8] 주석 2, p.21", "경영진 판단일 뿐 은행 합의 아님"),
    ("자본잠식 아님", "Total equity | 21,110 | 22,880 · Share capital | 2,000 | 2,000", "[H7] p.19", "자기자본비율 41.9% → 38.3% 하락 중"),
    ("배당 금지", "(iv) no dividends may be paid until the facility is refinanced.", "[H8] 주석 15, p.30", "은행 보호 장치. 우리에게는 간접 효과뿐"),
]
reassure_rows = [dict(zip(["factor", "quote", "loc", "limit"], x)) for x in reassure]

timeline = [
    ("e1", "event", "2026-08-01", None, "SCF 한도 £3.0m로 축소", "공급사 조기지급 창구 축소"),
    ("e2", "event", "2026-09-05", None, "모회사 £4.0m 증자 입금", "운전자본용"),
    ("e3", "risk", "2026-11-15", None, "최소 여유한도 £0.9m", "기본 시나리오에서 가장 빠듯한 달 (11월)"),
    ("e4", "risk", "2026-12-31", None, "EBITDA £2.5m 약정 테스트", "미달 시 추가 waiver 필요"),
    ("e5", "risk", "2027-03-31", None, "RCF £8.4m 만기", "갱신 조건 미합의"),
    ("s1", "ship", "2026-11-30", "2027-01-29", "11/30 선적분", "60일 O/A 만기 1/29"),
    ("s2", "ship", "2026-12-31", "2027-03-01", "12/31 선적분", "60일 O/A 만기 3/1"),
    ("s3", "ship", "2027-01-31", "2027-04-01", "1/31 선적분", "60일 O/A 만기 4/1 — RCF 만기 다음날"),
]
tl_rows = [dict(zip(["id", "kind", "date", "due", "label", "note"], x)) for x in timeline]

meta = [
    {"label": "d1_halden_dashboard_data.py", "value": CODE, "type": "code", "lang": "python"},
    {"label": "Input", "value": SRC},
]


def dump(name, rows):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps({"rows": rows, "meta": meta}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(name, len(rows))


dump("ratios", ratio_rows)
dump("checklist", check_rows)
dump("signals", signal_rows)
dump("reassure", reassure_rows)
dump("timeline", tl_rows)
