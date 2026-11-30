"""1일차: d1_buyers_raw.xlsx 품질 진단 (읽기만 함, 고치지 않음).

실행: uv run python scripts/d1_quality_check.py
출력: 진단 수치를 Markdown 조각으로 표준출력에 찍음.
      workbench/day1/outputs/d1_quality_report.md 의 숫자는 모두 이 스크립트 결과임.
"""

import re
import sys

import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")

SRC = "data/day1/d1_buyers_raw.xlsx"
DICT = "data/data_dictionary.xlsx"
BASE_DATE = pd.Timestamp("2026-09-30")  # readme 시트 기준일

df = pd.read_excel(SRC, sheet_name="buyers", dtype=object)
df.insert(0, "_excel_row", df.index + 2)  # 엑셀 행 번호(1행 = 헤더)
cols = [c for c in df.columns if c != "_excel_row"]


def h(t):
    print(f"\n## {t}\n")


def tname(v):
    if pd.isna(v):
        return "결측"
    if isinstance(v, str):
        return "str"
    if isinstance(v, (int,)) or (isinstance(v, float) and float(v).is_integer()):
        return "int"
    return type(v).__name__


# ---------------------------------------------------------------- 0. 개요
h("0. 개요")
print(f"행 {len(df)} · 열 {len(cols)} · 고유 buyer_id {df.buyer_id.nunique()}")

# ---------------------------------------------------------------- 1. 열별 유형 · 결측
h("1. 열별 값 유형 · 결측 · 고유값 수")
print("| 열 | 값 유형 분포 | 결측 | 빈 문자열 | 앞뒤 공백 | 고유값 |")
print("|---|---|---:|---:|---:|---:|")
for c in cols:
    s = df[c]
    types = s.map(tname).value_counts().to_dict()
    types.pop("결측", None)
    blank = s.map(lambda v: isinstance(v, str) and v.strip() == "").sum()
    ws = s.map(lambda v: isinstance(v, str) and v != v.strip()).sum()
    tstr = ", ".join(f"{k} {v}" for k, v in types.items())
    print(f"| {c} | {tstr} | {s.isna().sum()} | {blank} | {ws} | {s.nunique()} |")

# ---------------------------------------------------------------- 2. 범주형 값 분포
h("2. 범주형 열 값 분포")
for c in ["country", "country_code", "region", "industry", "segment", "buyer_type",
          "ar_currency", "oecd_crc", "ksure_insured"]:
    vc = df[c].map(lambda v: "(결측)" if pd.isna(v) else str(v)).value_counts()
    print(f"- **{c}**: " + ", ".join(f"`{k}` {v}" for k, v in vc.items()))

# ---------------------------------------------------------------- 3. 중복
h("3. 중복")
full_dup = df[df[cols].duplicated(keep=False)]
print("완전 중복(모든 열 동일) 행:", full_dup._excel_row.tolist(), full_dup.buyer_id.tolist())
id_dup = df[df.buyer_id.duplicated(keep=False)].sort_values(["buyer_id", "_excel_row"])
print("\n| buyer_id | 엑셀 행 | buyer_name | 다른 열 |")
print("|---|---|---|---|")
for bid, g in id_dup.groupby("buyer_id"):
    diff = [c for c in cols if g[c].astype(str).nunique() > 1]
    print(f"| {bid} | {', '.join(map(str, g._excel_row))} | "
          f"{' / '.join(f'`{n}`' for n in g.buyer_name)} | {', '.join(diff) or '없음(완전 중복)'} |")
# 이름 정규화 후 같은 바이어
norm = df.buyer_name.str.lower().str.replace(r"[^a-z0-9]", "", regex=True)
nd = df[norm.duplicated(keep=False)]
print("\n정규화 이름(소문자·영숫자만) 기준 중복 buyer_id:", sorted(nd.buyer_id.unique()))
print("buyer_id 형식(B+3자리) 위반:", df[~df.buyer_id.str.fullmatch(r"B\d{3}")].buyer_id.tolist())

# ---------------------------------------------------------------- 4. 숫자처럼 보이는 글자
h("4. 숫자 열에 들어간 글자(str) 값")
print("| 열 | 엑셀 행 | buyer_id | 원값 | 유형 |")
print("|---|---|---|---|---|")


def kind(v):
    t = v.strip()
    if re.fullmatch(r"[\d,]+", t):
        return "천 단위 쉼표"
    if re.fullmatch(r"(USD|US\$|EUR|€|\$)\s*[\d,.]+", t):
        return "통화 기호 붙음"
    if re.fullmatch(r"[\d.]+\s*[kKmM]", t):
        return "k/M 약어"
    if re.search(r"[만천억]", t):
        return "한글 단위·어림(약)"
    if re.fullmatch(r"\d+\s*(일|days?)", t):
        return "단위 붙음"
    if t in ("-",):
        return "기호(-)"
    return "숫자 아님(문자)"


for c in ["ar_balance", "max_dpd_days", "overdue_amount", "pay_score", "oecd_crc",
          "revenue_usd_fy2025", "current_ratio_fy2025", "debt_to_equity_fy2025",
          "dso_fy2025", "op_margin_fy2025"]:
    for _, r in df[df[c].map(lambda v: isinstance(v, str))].iterrows():
        if c == "oecd_crc" and r[c] == "-":
            continue  # 정의상 허용 기호 — 아래 별도 집계
        print(f"| {c} | {r._excel_row} | {r.buyer_id} | `{r[c]}` | {kind(r[c])} |")
print(f"\noecd_crc `-` 개수: {(df.oecd_crc == '-').sum()} (사전: 분류 대상 아님, 숫자 0과 다름)")
ov_float = df[df.overdue_amount.map(lambda v: isinstance(v, float) and not pd.isna(v) and not float(v).is_integer())]
print("overdue_amount 소수점 값:", ov_float[["_excel_row", "buyer_id", "overdue_amount"]].values.tolist())

# ---------------------------------------------------------------- 5. 날짜 형식
h("5. since_date 형식 종류")
PATTERNS = [
    ("YYYY-MM-DD", r"\d{4}-\d{2}-\d{2}", "%Y-%m-%d"),
    ("YYYY.M.D", r"\d{4}\.\d{1,2}\.\d{1,2}", "%Y.%m.%d"),
    ("DD/MM/YYYY", r"\d{2}/\d{2}/\d{4}", "%d/%m/%Y"),
    ("Mon D YYYY", r"[A-Z][a-z]{2} \d{1,2} \d{4}", "%b %d %Y"),
]


def fmt(v):
    if not isinstance(v, str):
        return "문자 아님", None
    for name, pat, f in PATTERNS:
        if re.fullmatch(pat, v.strip()):
            return name, f
    return "기타", None


fm = df.since_date.map(lambda v: fmt(v)[0])
print("| 형식 | 건수 | 예시 3개 |")
print("|---|---:|---|")
for name, g in df.groupby(fm):
    ex = ", ".join(f"`{x}`" for x in g.since_date.head(3))
    print(f"| {name} | {len(g)} | {ex} |")

slash = df[fm == "DD/MM/YYYY"].since_date
a = slash.str.slice(0, 2).astype(int)
b = slash.str.slice(3, 5).astype(int)
print(f"\nDD/MM 판단 근거: 앞자리>12 {int((a > 12).sum())}건, 가운데>12 {int((b > 12).sum())}건, "
      f"둘 다 ≤12(일/월 모호) {int(((a <= 12) & (b <= 12)).sum())}건")


def parse(v):
    _, f = fmt(v)
    return pd.to_datetime(v.strip(), format=f) if f else pd.NaT


parsed = df.since_date.map(parse)
print(f"파싱 실패 {parsed.isna().sum()}건 · 최소 {parsed.min().date()} · 최대 {parsed.max().date()}")
print("기준일(2026-09-30) 이후:", df[parsed > BASE_DATE][["_excel_row", "buyer_id", "since_date"]].values.tolist())

# ---------------------------------------------------------------- 6. 값 범위 · 열 사이 정합
h("6. 값 범위 · 열 간 정합")


def to_num(v):
    return pd.to_numeric(v, errors="coerce")


num = {c: df[c].map(to_num) for c in ["ar_balance", "max_dpd_days", "overdue_amount", "pay_score",
                                      "revenue_usd_fy2025", "current_ratio_fy2025",
                                      "debt_to_equity_fy2025", "dso_fy2025", "op_margin_fy2025"]}
print("| 열 | 숫자로 읽힌 수 | 최소 | 중앙값 | 최대 | 음수 |")
print("|---|---:|---:|---:|---:|---:|")
for c, s in num.items():
    print(f"| {c} | {s.notna().sum()} | {s.min():g} | {s.median():g} | {s.max():g} | {(s < 0).sum()} |")

print("\npay_score < 50:", df[num["pay_score"] < 50][["_excel_row", "buyer_id", "pay_score"]].values.tolist())
print("debt_to_equity 음수(자본잠식):", df[num["debt_to_equity_fy2025"] < 0][["_excel_row", "buyer_id", "debt_to_equity_fy2025"]].values.tolist())
print("current_ratio < 0.5:", df[num["current_ratio_fy2025"] < 0.5][["_excel_row", "buyer_id", "current_ratio_fy2025"]].values.tolist())
dpd, ov, ar = num["max_dpd_days"], num["overdue_amount"], num["ar_balance"]
print("연체일>0 인데 미납액=0:", df[(dpd > 0) & (ov == 0)].buyer_id.tolist())
print("미납액>0 인데 연체일=0:", df[(ov > 0) & (dpd == 0)].buyer_id.tolist())
print("미납액 > 잔액(숫자로 읽힌 행만):", df[(ov > ar)][["buyer_id", "ar_balance", "overdue_amount"]].values.tolist())
print("잔액 결측 행:", df[df.ar_balance.isna()][["_excel_row", "buyer_id", "max_dpd_days", "overdue_amount"]].values.tolist())
print("dpd 91일 이상:", df[dpd >= 91][["buyer_id", "max_dpd_days"]].values.tolist())

# 통화 기호 ¥ — JPY/CNY 모호
yen = df[df.ar_currency.isin(["¥"])]
print("ar_currency `¥` 행:", yen[["_excel_row", "buyer_id", "country_code"]].values.tolist())
print("통화별 국가코드:", df.groupby("ar_currency").country_code.unique().map(list).to_dict())

# 재무 요약문 vs 매출 숫자
txt_rev = df.fin_summary_text.str.extract(r"USD ([\d.]+)M")[0].astype(float) * 1e6
rev = num["revenue_usd_fy2025"]
mis = df[(txt_rev.notna()) & (rev.notna()) & ((txt_rev - rev).abs() > 0.05e6 + 1)]
print("요약문 매출(USD xM) vs revenue 불일치(±0.05M 초과):",
      mis[["buyer_id", "revenue_usd_fy2025"]].assign(txt=txt_rev[mis.index]).values.tolist())
print("revenue 결측인데 요약문에 매출 있음:", df[rev.isna() & txt_rev.notna()].buyer_id.tolist())
print("revenue 결측 행의 요약문 종류:", df[rev.isna()].fin_summary_text.str.slice(0, 50).value_counts().to_dict())
fin = ["revenue_usd_fy2025", "current_ratio_fy2025", "debt_to_equity_fy2025", "dso_fy2025", "op_margin_fy2025"]
allna = df[df[fin].isna().all(axis=1)]
print(f"재무 5개 열 모두 결측: {len(allna)}행")

# 국가명 vs 코드, 세그먼트 vs 유형
print("country 표기별 코드:", df.groupby("country").country_code.unique().map(list).to_dict())
print("industry 결측 행:", df[df.industry.isna()][["_excel_row", "buyer_id", "segment"]].values.tolist())

# ---------------------------------------------------------------- 7. 결제조건 표기
h("7. payment_terms_raw")
pt = df.payment_terms_raw
print(f"원값 고유 {pt.nunique()} · strip 후 {pt.str.strip().nunique()} · "
      f"strip+대문자 후 {pt.str.strip().str.upper().nunique()}")
# 사전 시트는 3행째가 헤더(raw_variant · raw_upper · payment_method), 조회 키는 TRIM·UPPER
pmap = pd.read_excel(DICT, sheet_name="payment_terms_map", header=2, dtype=str)
lookup = dict(zip(pmap.raw_upper, pmap.payment_method))
key = pt.str.strip().str.upper()
print(f"map 표기 {len(pmap)}종 · 표준코드 {pmap.payment_method.nunique()}종")
print(f"원값 그대로 raw_upper와 일치: {pt.isin(lookup).sum()}/{len(pt)}행 · "
      f"TRIM·UPPER 후 일치: {key.isin(lookup).sum()}/{len(pt)}행")
unk = df.loc[~key.isin(lookup), ["_excel_row", "buyer_id", "payment_terms_raw"]]
print("TRIM·UPPER 후에도 map에 없는 표기:", unk.values.tolist())
print("TRIM·UPPER 후 코드 분포:", key.map(lookup).fillna("(매핑 없음)").value_counts().to_dict())
ws = df[pt != pt.str.strip()]
print(f"앞뒤 공백 {len(ws)}행 예:", [repr(v) for v in ws.payment_terms_raw.head(5)])
print("한글 표기:", sorted({v for v in pt if re.search(r'[가-힣]', v)}))
