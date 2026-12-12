# 메쿠나 빌드 기반 6색 판정 엔진 (OCR 불확실 시 절대 폐품 분류 금지)
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List

import yaml
from rapidfuzz import fuzz

from src.models.item import ItemTooltip, JudgmentColor, JudgmentResult


def _norm(text: str) -> str:
    """공백·특수문자를 제거해 한국어 OCR 띄어쓰기 오차를 흡수한다."""
    return re.sub(r"[\s·•:\[\]()]+", "", text)


class StashJudgeEngine:
    """한국어 툴팁을 분석해 6색 판정과 간략 사유를 반환한다."""

    def __init__(self, profile_path: Path, min_confidence: float = 0.55) -> None:
        self.profile_path = profile_path
        self.min_confidence = min_confidence
        self.profile: Dict = {}
        self.reload()

    def reload(self) -> None:
        """디스크에서 빌드 프로필 YAML을 다시 불러온다."""
        self.profile = yaml.safe_load(self.profile_path.read_text(encoding="utf-8"))

    def judge(self, tooltip: ItemTooltip) -> JudgmentResult:
        # 1. 안전 최우선: OCR 신뢰도 미달 또는 텍스트/속성 누락 시 절대 폐품 금지 -> 확인필요(노란색)
        if tooltip.ocr_confidence < self.min_confidence or not tooltip.raw_text.strip():
            return JudgmentResult(
                color=JudgmentColor.REVIEW,
                reason=f"OCR 신뢰도 낮음({tooltip.ocr_confidence:.0%}) · 직접 확인 필요",
                tooltip=tooltip,
            )

        # 2. 재료/소환물/룬/보석/인장 -> 재료(청록색)
        if tooltip.is_material:
            return JudgmentResult(
                color=JudgmentColor.MATERIAL,
                reason="재료/룬/소모품 항목",
                tooltip=tooltip,
            )

        # 3. 신화 고유 / 빌드 핵심 고유 아이템 체크 (공백 제거 후 매칭)
        name_and_raw = f"{tooltip.name} {tooltip.raw_text}"
        norm_blob = _norm(name_and_raw)
        if "신화" in norm_blob:
            return JudgmentResult(
                color=JudgmentColor.KEEP,
                reason="신화 등급 아이템 · 무조건 보관",
                score=100.0,
                tooltip=tooltip,
            )

        for mythic in self.profile.get("mythic_uniques", []):
            if _norm(mythic) in norm_blob or fuzz.partial_ratio(_norm(mythic), norm_blob) >= 82:
                return JudgmentResult(
                    color=JudgmentColor.KEEP,
                    reason=f"신화 고유({mythic}) · 무조건 보관",
                    score=100.0,
                    tooltip=tooltip,
                )

        for uniq in self.profile.get("core_uniques", []):
            if _norm(uniq) in norm_blob or fuzz.partial_ratio(_norm(uniq), norm_blob) >= 82:
                if tooltip.greater_affixes >= 1:
                    return JudgmentResult(
                        color=JudgmentColor.UPGRADE,
                        reason=f"핵심 고유({uniq}) + 상급 속성 {tooltip.greater_affixes}GA",
                        score=95.0,
                        tooltip=tooltip,
                    )
                return JudgmentResult(
                    color=JudgmentColor.KEEP,
                    reason=f"빌드 핵심 고유({uniq})",
                    score=85.0,
                    tooltip=tooltip,
                )

        if "고유" in norm_blob:
            return JudgmentResult(
                color=JudgmentColor.REVIEW,
                reason="고유 아이템(빌드 외) · 직접 확인 필요",
                score=70.0,
                tooltip=tooltip,
            )

        # 4. 속성(Affix) 파싱이 전혀 안 된 경우 -> 폐품 금지, 확인필요(노란색)
        if not tooltip.affixes:
            return JudgmentResult(
                color=JudgmentColor.REVIEW,
                reason="속성 인식 불완전 · 직접 확인 필요",
                tooltip=tooltip,
            )

        # 5. 빌드 유효옵 매칭
        priority_map = self.profile.get("priority_affixes", {})
        targets: List[str] = list(priority_map.get(tooltip.slot, [])) + list(priority_map.get("global", []))
        targets = list(dict.fromkeys(targets))

        matched: List[str] = []
        for aff in tooltip.affixes:
            norm_aff = _norm(aff)
            for t in targets:
                norm_t = _norm(t)
                if (norm_t in norm_aff or fuzz.partial_ratio(norm_t, norm_aff) >= 80) and t not in matched:
                    matched.append(t)
                    break

        match_count = len(matched)
        aspect_hit = any(
            _norm(asp) in norm_blob or fuzz.partial_ratio(_norm(asp), norm_blob) >= 80
            for asp in self.profile.get("core_aspects", [])
        )

        # 6. 6색 판정 분기
        if match_count >= 3 or (match_count >= 2 and tooltip.greater_affixes >= 2):
            return JudgmentResult(
                color=JudgmentColor.UPGRADE,
                reason=f"유효옵 {match_count}개({', '.join(matched[:3])}) · 교체 후보",
                matched_affixes=matched,
                score=90.0,
                tooltip=tooltip,
            )

        if match_count >= 2 or (match_count >= 1 and tooltip.greater_affixes >= 1):
            return JudgmentResult(
                color=JudgmentColor.KEEP,
                reason=f"유효옵 {match_count}개({', '.join(matched[:2])}) · 보관",
                matched_affixes=matched,
                score=75.0,
                tooltip=tooltip,
            )

        if aspect_hit:
            return JudgmentResult(
                color=JudgmentColor.ASPECT,
                reason="빌드 핵심 위상 추출용",
                matched_affixes=matched,
                score=60.0,
                tooltip=tooltip,
            )

        # 선조 등급은 최소 확인필요(노란색) 이상으로 보호 (절대 자동 폐품 금지)
        if tooltip.rarity == "선조" or "선조" in norm_blob:
            return JudgmentResult(
                color=JudgmentColor.REVIEW,
                reason=f"선조 아이템(유효옵 {match_count}개) · 직접 확인 필요",
                matched_affixes=matched,
                score=50.0,
                tooltip=tooltip,
            )

        # 유효옵 0~1개이고 위상도 미매칭이며, 한글 속성이 3줄 이상 + OCR 신뢰도 0.80 이상일 때만 폐품후보
        korean_affixes = [a for a in tooltip.affixes if re.search(r"[가-힣]{2,}", a)]
        if tooltip.ocr_confidence >= 0.80 and len(korean_affixes) >= 3:
            return JudgmentResult(
                color=JudgmentColor.JUNK,
                reason=f"유효옵 부족({match_count}개) · 폐품 후보",
                matched_affixes=matched,
                score=20.0,
                tooltip=tooltip,
            )

        return JudgmentResult(
            color=JudgmentColor.REVIEW,
            reason="판정 경계 모호 · 직접 확인 필요",
            matched_affixes=matched,
            score=40.0,
            tooltip=tooltip,
        )
