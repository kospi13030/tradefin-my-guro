"""2일차: 정제 결과(d2_buyers_clean.csv) 검증 — 정제규칙.md의 실행 가능한 판.

실행(저장소 맨 위): uv run pytest -q
결과 파일은 scripts/clean_buyers.py가 만든다. 파일이 없으면 먼저 그 스크립트를 실행한다.
"""

from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[3]
CLEAN_CSV = ROOT / "workbench/day2/outputs/d2_buyers_clean.csv"

EXPECTED_ROWS = 150
CCY_ALLOWED = {"USD", "EUR", "JPY", "CNY"}
AMOUNT_COLS = ["amt_num", "ar_balance_usd"]


@pytest.fixture(scope="module")
def clean() -> pd.DataFrame:
    if not CLEAN_CSV.exists():
        pytest.fail(f"{CLEAN_CSV} 없음 — 먼저 `uv run python scripts/clean_buyers.py` 실행")
    return pd.read_csv(CLEAN_CSV)


def test_row_count(clean):
    """행 수: 정제 전후 150행(행 삭제 없음)."""
    assert len(clean) == EXPECTED_ROWS


def test_buyer_id_unique(clean):
    """ID 유일: buyer_id 빈칸 · 중복 없음, 첫 열."""
    assert clean.columns[0] == "buyer_id"
    assert clean["buyer_id"].notna().all()
    assert clean["buyer_id"].is_unique


def test_currency_four_kinds(clean):
    """통화 4종: ccy_clean이 USD · EUR · JPY · CNY만, 4종 모두 있음(규칙 1)."""
    assert clean["ccy_clean"].notna().all()
    assert set(clean["ccy_clean"]) == CCY_ALLOWED


@pytest.mark.parametrize("col", AMOUNT_COLS)
def test_amount_non_negative(clean, col):
    """금액 ≥ 0: 숫자로 변환됐고(규칙 2) 빈칸 · 음수 없음."""
    assert pd.api.types.is_numeric_dtype(clean[col]), f"{col}이 숫자형이 아님"
    assert clean[col].notna().all()
    assert (clean[col] >= 0).all(), clean.loc[clean[col] < 0, ["buyer_id", col]]


def test_unit_flag_b072(clean):
    """B072 단위 플래그: B072만 unit_flag=1이고, ÷1,000 보정 후 EUR 8,320 → 9,665.37 USD(규칙 4)."""
    flagged = clean.loc[clean["unit_flag"] == 1, "buyer_id"].tolist()
    assert flagged == ["B072"]
    b072 = clean.set_index("buyer_id").loc["B072"]
    assert b072["amt_num"] == pytest.approx(8_320)
    assert b072["ar_balance_usd"] == pytest.approx(9_665.37, abs=0.01)
    assert set(clean["unit_flag"]) <= {0, 1}
