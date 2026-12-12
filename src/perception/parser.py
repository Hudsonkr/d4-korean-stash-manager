# 한국어 디아블로4 툴팁 텍스트 파서
from __future__ import annotations

import re
from typing import List

from src.models.item import ItemTooltip

RARITY_KEYWORDS = ["신화", "고유", "선조", "전설", "희귀", "마법", "일반"]
SLOT_KEYWORDS = [
    "투구", "가슴 방어구", "장갑", "바지", "장화",
    "목걸이", "반지", "한손 무기", "양손 무기", "마법봉", "단검", "지팡이", "중심점",
]
MATERIAL_KEYWORDS = [
    "룬", "보석", "인장", "나침반", "공물", "소환", "재료",
    "비약", "향", "열쇠", "악몽의 인장", "지옥물결", "보스",
]


def parse_korean_tooltip(lines: List[str], confidence: float, image_hash: str = "") -> ItemTooltip:
    """OCR로 추출된 줄 목록을 ItemTooltip 객체로 구조화한다."""
    raw_text = "\n".join(lines)
    tooltip = ItemTooltip(
        raw_text=raw_text,
        ocr_confidence=confidence,
        image_hash=image_hash,
    )

    if not lines:
        return tooltip

    tooltip.name = lines[0]

    # 등급 및 부위 탐지
    header_blob = " ".join(lines[:5])
    for r in RARITY_KEYWORDS:
        if r in header_blob:
            tooltip.rarity = r
            break

    for s in SLOT_KEYWORDS:
        if s in header_blob:
            tooltip.slot = s
            break

    # 재료 판별
    for m in MATERIAL_KEYWORDS:
        if m in raw_text:
            tooltip.is_material = True
            break

    # 아이템 위력 추출 (예: "아이템 위력 800", "800 아이템 위력")
    power_match = re.search(r"아이템\s*위력\s*(\d{3,4})|(\d{3,4})\s*아이템\s*위력", raw_text)
    if power_match:
        val = power_match.group(1) or power_match.group(2)
        tooltip.item_power = int(val)

    # 상급 속성(GA) 개수 추정 (선조/★/별 표기 등)
    ga_count = raw_text.count("★") + raw_text.count("*")
    if "선조" in header_blob and ga_count == 0:
        ga_count = 1
    tooltip.greater_affixes = ga_count

    # 속성(Affix) 및 위상 분리
    affixes: List[str] = []
    for line in lines[1:]:
        clean = line.strip()
        if not clean:
            continue
        if "위상" in clean or clean.startswith("•") and len(clean) > 25:
            if not tooltip.aspect_name:
                tooltip.aspect_name = clean
            continue
        # 수치(+ 또는 %)가 포함된 줄을 속성 후보로 수집
        if re.search(r"[+\-]?\d+(\.\d+)?%?", clean) and ("아이템 위력" not in clean):
            affixes.append(clean)

    tooltip.affixes = affixes
    return tooltip
