# 아이템 툴팁 및 6색 판정 결과 데이터 모델
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional


class JudgmentColor(str, Enum):
    """6색 판정 등급 정의."""
    KEEP = "keep"           # 보관 (녹색) - 빌드 핵심 유효옵/선조/고유/신화
    JUNK = "junk"           # 폐품후보 (빨간색) - 명확히 비유효옵이며 신뢰도 충분
    UPGRADE = "upgrade"     # 교체후보 (파란색) - 현재 기준보다 높은 잠재력/GA
    ASPECT = "aspect"       # 위상 (보라색) - 빌드 핵심 위상 추출용
    MATERIAL = "material"   # 재료 (청록색) - 룬, 소환 재료, 보석, 인장 등
    REVIEW = "review"       # 확인필요 (노란색) - OCR 불확실/미확인/모호함 (절대 폐품 금지)


COLOR_META = {
    JudgmentColor.KEEP: {"label": "보관", "hex": "#22C55E", "bg": "rgba(34, 197, 94, 0.22)"},
    JudgmentColor.JUNK: {"label": "폐품후보", "hex": "#EF4444", "bg": "rgba(239, 68, 68, 0.22)"},
    JudgmentColor.UPGRADE: {"label": "교체후보", "hex": "#3B82F6", "bg": "rgba(59, 130, 246, 0.22)"},
    JudgmentColor.ASPECT: {"label": "위상", "hex": "#A855F7", "bg": "rgba(168, 85, 247, 0.22)"},
    JudgmentColor.MATERIAL: {"label": "재료", "hex": "#06B6D4", "bg": "rgba(6, 182, 212, 0.22)"},
    JudgmentColor.REVIEW: {"label": "확인필요", "hex": "#EAB308", "bg": "rgba(234, 179, 8, 0.22)"},
}


@dataclass
class ItemTooltip:
    """OCR로 추출 및 파싱된 아이템 툴팁 구조."""
    raw_text: str
    name: str = ""
    rarity: str = ""          # 신화, 고유, 선조, 전설, 희귀, 일반
    slot: str = ""            # 투구, 가슴 방어구, 장갑, 바지, 장화, 목걸이, 반지, 한손 무기, 중심점 등
    is_ancestral: bool = False
    item_power: int = 0
    greater_affixes: int = 0  # 상급 속성(GA) 개수
    affixes: List[str] = field(default_factory=list)
    implicit_affixes: List[str] = field(default_factory=list)
    tempered_affixes: List[str] = field(default_factory=list)
    unique_effect: str = ""
    aspect_name: str = ""
    skill_ranks: Dict[str, int] = field(default_factory=dict)
    affix_values: Dict[str, float] = field(default_factory=dict)
    is_material: bool = False
    ocr_confidence: float = 0.0
    line_confidences: List[float] = field(default_factory=list)
    image_hash: str = ""


@dataclass
class JudgmentResult:
    """판정 엔진의 최종 출력."""
    color: JudgmentColor
    reason: str
    matched_affixes: List[str] = field(default_factory=list)
    score: float = 0.0
    tooltip: Optional[ItemTooltip] = None
    cached: bool = False
