"""바이어 리스크 보드 — design.md 색 토큰의 글자/바탕 대비를 계산한다(WCAG 2.x 상대 휘도).

실행: uv run python scripts/board_contrast.py
기준: 글자와 바탕의 대비 4.5 : 1 이상. 출력은 design.md 대비 표에 그대로 옮긴다.
"""

COLORS = {
    "bg": "#F7F6F3",
    "surface": "#FFFFFF",
    "border": "#E3E0DA",
    "text": "#1C1B19",
    "text-sub": "#5E5A53",
    "accent": "#1D4F73",
    "on-color": "#FFFFFF",  # 등급 색 · 강조 색 위의 글자
    "grade-s": "#1B7A47",
    "grade-a": "#5A7314",
    "grade-b": "#9A5700",
    "grade-c": "#B3261E",
}

# (글자, 바탕, 쓰는 곳)
PAIRS = [
    ("text", "bg", "본문 글자 / 배경"),
    ("text", "surface", "본문 글자 · KPI 숫자 / 카드 면"),
    ("text-sub", "bg", "보조 글자 / 배경(기준일 · 바닥글)"),
    ("text-sub", "surface", "보조 글자 / 카드 면(설명 · 표 머리)"),
    ("accent", "surface", "강조 글자(슬라이더 값 · 링크) / 카드 면"),
    ("on-color", "accent", "흰 글자 / 강조 면(단추)"),
    ("on-color", "grade-s", "등급 라벨 S(흰 글자) / S 색"),
    ("on-color", "grade-a", "등급 라벨 A(흰 글자) / A 색"),
    ("on-color", "grade-b", "등급 라벨 B(흰 글자) / B 색"),
    ("on-color", "grade-c", "등급 라벨 C(흰 글자) / C 색"),
    ("grade-c", "surface", "C 색 글자(+곳 · +$ 줄) / 카드 면"),
]


def lum(hex_: str) -> float:
    h = hex_.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def ratio(fg: str, bg: str) -> float:
    a, b = sorted([lum(fg), lum(bg)], reverse=True)
    return (a + 0.05) / (b + 0.05)


def main() -> None:
    print("| 글자 | 바탕 | 쓰는 곳 | 대비 | 4.5 이상 |")
    print("|---|---|---|---:|---|")
    worst = None
    for fg, bg, where in PAIRS:
        r = ratio(COLORS[fg], COLORS[bg])
        worst = r if worst is None else min(worst, r)
        print(f"| `{fg}` {COLORS[fg]} | `{bg}` {COLORS[bg]} | {where} | {r:.2f} : 1 | {'예' if r >= 4.5 else '아니오'} |")
    print(f"\n가장 낮은 값: {worst:.2f} : 1")


if __name__ == "__main__":
    main()
