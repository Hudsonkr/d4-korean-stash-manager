# S16 정전기장 지속 피해 빌드 - 검증 전 폐품 판정 잠금
from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import yaml

from src.models.item import ItemTooltip, JudgmentColor, JudgmentResult


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    return re.sub(r"[\s·•:★*\[\]()]+", "", text)


def _affix_key(text: str) -> str:
    # 괄호 안의 범위([125-149]), 강인함((강인함-10.9%)) 및 수치를 제거해 순수 한글 옵션명만 추출
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"\[[^\]]*\]?", "", text)
    text = re.sub(r"\([^)]*\)?", "", text)
    text = re.sub(r"[+\-]?\d+(?:[.,]\d+)?\s*%?\s*[x×]?", "", text)
    return _norm(text).strip("+-×%.,~–")


class StashJudgeEngine:
    def __init__(self, profile_path: Path, min_confidence: float = 0.55) -> None:
        self.profile_path = profile_path
        self.min_confidence = min_confidence
        self.reload()

    def reload(self) -> None:
        profile = yaml.safe_load(self.profile_path.read_text(encoding="utf-8"))
        if not isinstance(profile, dict) or not isinstance(profile.get("priority_affixes"), dict):
            raise ValueError("잘못된 빌드 프로필")
        self.profile = profile

    def judge(self, tooltip: ItemTooltip) -> JudgmentResult:
        def result(color, reason, matched=None, score=0.0):
            return JudgmentResult(color=color, reason=reason, matched_affixes=matched or [],
                                  score=score, tooltip=tooltip)

        if tooltip.ocr_confidence < self.min_confidence or not tooltip.raw_text.strip():
            return result(JudgmentColor.REVIEW, "OCR 신뢰도 부족")
        if tooltip.rarity == "신화":
            return result(JudgmentColor.KEEP, "신화 장비", score=100)
        name = _norm(tooltip.name)
        if any(name == _norm(n) for n in self.profile.get("mythic_uniques", [])):
            return result(JudgmentColor.KEEP, "신화 장비 이름 일치", score=100)
        if any(name == _norm(n) for n in self.profile.get("core_uniques", [])):
            return result(JudgmentColor.KEEP, "빌드 핵심 고유 장비", score=85)
        if tooltip.is_material and not tooltip.slot:
            return result(JudgmentColor.MATERIAL, "재료/소모품")
        if tooltip.rarity == "고유":
            return result(JudgmentColor.REVIEW, "고유 장비 직접 확인")
        slots = self.profile.get("priority_affixes", {})
        if tooltip.slot not in slots or not tooltip.affixes:
            return result(JudgmentColor.REVIEW, "부위 또는 속성 인식 불완전")

        # 개별 줄 신뢰도 확인: 인식 실패한 줄이 있으면 확인필요로 격리
        if tooltip.line_confidences and min(tooltip.line_confidences) < 0.45:
            return result(JudgmentColor.REVIEW, "확인필요: 일부 옵션 OCR 신뢰도 낮음")

        targets = {_affix_key(t): t for t in slots[tooltip.slot]}
        primary = {_affix_key(t) for t in self.profile.get("primary_affixes", {}).get(tooltip.slot, [])}
        keys = {_affix_key(a) for a in tooltip.affixes if _affix_key(a)}
        matched = [label for key, label in targets.items() if any(key in k or k in key for k in keys)]
        primary_hit = any(pk in k or k in pk for pk in primary for k in keys)
        matched_str = " + ".join(matched[:3]) if matched else ""

        if (primary_hit and len(matched) >= 2 and tooltip.greater_affixes >= 1) or len(matched) >= 3:
            ga_tag = f" {tooltip.greater_affixes}GA" if tooltip.greater_affixes >= 1 else ""
            return result(JudgmentColor.UPGRADE, f"교체후보: {matched_str}{ga_tag}", matched, 90)
        if primary_hit or len(matched) >= 2:
            return result(JudgmentColor.KEEP, f"보관: {matched_str}", matched, 75)
        aspect = _norm(tooltip.aspect_name)
        if aspect and any(aspect == _norm(n) for n in self.profile.get("core_aspects", [])):
            return result(JudgmentColor.ASPECT, f"위상: {tooltip.aspect_name}", matched, 60)

        if len(tooltip.affixes) >= 3 and tooltip.rarity in ("전설", "희귀", "마법", "일반") and not tooltip.is_ancestral:
            return result(
                JudgmentColor.JUNK,
                "폐품후보: 핵심 옵션 없음, 보호 대상 없음, 모든 옵션 인식 완료",
                matched,
                20.0,
            )
        return result(JudgmentColor.REVIEW, "확인필요: 판정 근거 불충분", matched)
