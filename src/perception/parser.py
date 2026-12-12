# 한국어 디아블로4 툴팁 텍스트 파서
from __future__ import annotations

import re
from typing import List

from src.models.item import ItemTooltip

RARITY_KEYWORDS = ["신화", "고유", "전설", "희귀", "마법", "일반"]
SLOT_KEYWORDS = [
    "투구", "가슴 방어구", "장갑", "바지", "장화",
    "목걸이", "반지", "한손 무기", "양손 무기", "마법봉", "단검", "지팡이", "중심점",
]
MATERIAL_KEYWORDS = [
    "룬", "보석", "인장", "나침반", "공물", "소환", "재료",
    "비약", "향", "열쇠", "악몽의 인장", "지옥물결", "보스",
]


def parse_korean_tooltip(
    lines: List[str],
    confidence: float,
    image_hash: str = "",
    line_confidences: List[float] | None = None,
) -> ItemTooltip:
    """OCR로 추출된 줄 목록을 ItemTooltip 객체로 구조화한다."""
    raw_text = "\n".join(lines)
    tooltip = ItemTooltip(
        raw_text=raw_text,
        ocr_confidence=confidence,
        line_confidences=list(line_confidences or []),
        image_hash=image_hash,
    )

    if not lines:
        return tooltip

    for line in lines[:4]:
        s = line.strip()
        if s and not re.match(r"^(?:탭\s*편집|궤짝\s*\d*|더|품|\d+)$", s):
            tooltip.name = s
            break
    if not tooltip.name:
        tooltip.name = lines[0]

    # 등급 및 부위 탐지
    header_blob = " ".join(lines[:5])
    tooltip.is_ancestral = "선조" in header_blob
    for r in RARITY_KEYWORDS:
        if r in header_blob:
            tooltip.rarity = r
            break

    for s in SLOT_KEYWORDS:
        if s in header_blob:
            tooltip.slot = s
            break

    # 재료 판별
    # 장비 설명의 '소환', '보스', '향상' 등은 재료 분류 근거가 아니다.
    if not tooltip.slot:
        tooltip.is_material = any(
            re.search(r"(?:^|\s)(?:룬|보석|인장|나침반|공물|소환 재료|재료|비약|향|열쇠)$", line.strip())
            for line in lines[:3]
        )

    # 아이템 위력 추출 (예: "아이템 위력 800", "800 아이템 위력")
    power_match = re.search(r"아이템\s*위력\s*(\d{3,4})|(\d{3,4})\s*아이템\s*위력", raw_text)
    if power_match:
        val = power_match.group(1) or power_match.group(2)
        tooltip.item_power = int(val)

    # 상급 속성(GA) 개수 추정 (선조/★/별 표기 등)
    # 선조 등급만으로 GA 개수를 만들어내지 않는다.
    tooltip.greater_affixes = sum(1 for line in lines[1:]
                                  if re.match(r"^\s*[★*]\s*", line))

    # 속성(Affix) 및 위상 분리
    affixes: List[str] = []
    for line in lines[1:]:
        clean = line.strip()
        if not clean:
            continue
        if "위상" in clean:
            if not tooltip.aspect_name:
                tooltip.aspect_name = clean
            continue
        # 수치(+ 또는 %)가 포함된 줄을 속성 후보로 수집
        num_match = re.search(r"([+\-]?\d+(?:\.\d+)?)\s*%?", clean)
        if num_match and ("아이템 위력" not in clean) and ("내구도" not in clean) and ("요구 레벨" not in clean):
            affixes.append(clean)
            try:
                val = float(num_match.group(1).replace("+", ""))
                tooltip.affix_values[clean] = val
            except ValueError:
                pass
            # 기술 등급 추출 (예: "+3 눈보라", "눈보라 기술 등급 +3")
            rank_match = re.search(r"(?:\+(\d+)\s*([가-힣\s]+)|([가-힣\s]+?)\s*기술\s*등급\s*\+(\d+))", clean)
            if rank_match:
                if rank_match.group(1) and rank_match.group(2):
                    tooltip.skill_ranks[rank_match.group(2).strip()] = int(rank_match.group(1))
                elif rank_match.group(3) and rank_match.group(4):
                    tooltip.skill_ranks[rank_match.group(3).strip()] = int(rank_match.group(4))

    tooltip.affixes = affixes
    return tooltip
