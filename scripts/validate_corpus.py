# 한국어 OCR + 파서 + 6색 판정 엔진 종단간(E2E) 120장 검증 스크립트
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.judge.engine import StashJudgeEngine
from src.models.item import JudgmentColor
from src.perception.ocr_engine import LocalKoreanOCR
from src.perception.parser import parse_korean_tooltip


def render_tooltip(lines: list[str], truncated: bool = False) -> np.ndarray:
    w, h = 440, 60 + len(lines) * 30
    img = Image.new("RGB", (w, h), (18, 20, 26))
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(r"C:\Windows\Fonts\malgun.ttf", 19)
    y = 20
    for idx, line in enumerate(lines):
        color = (235, 200, 120) if idx == 0 else (225, 225, 225)
        draw.text((20, y), line, fill=color, font=font)
        y += 28
    arr = np.array(img)
    if truncated:
        arr = arr[: h // 2, :]
    return arr


def build_cases():
    cases = []
    # 1. 보관 (신화/고유/핵심옵션) - 36장
    for i in range(12):
        cases.append((
            ["할리퀸 관모", "신화 고유 투구", "아이템 위력 800", "+20 재사용 대기시간 감소", "+1000 최대 생명력"],
            JudgmentColor.KEEP, "투구", "신화", False
        ))
        cases.append((
            ["전류의 남동석", "고유 반지", "아이템 위력 800", "+12% 공격 속도", "+40% 번개 피해"],
            JudgmentColor.KEEP, "반지", "고유", False
        ))
        cases.append((
            ["폭풍의 마법봉", "전설 한손 무기", "아이템 위력 800", "+65.0% 지속 피해", "+120 지능"],
            JudgmentColor.KEEP, "한손 무기", "전설", False
        ))
    # 2. 폐품후보 (비유효옵) - 36장
    for i in range(18):
        cases.append((
            ["낡은 바지", "전설 바지", "아이템 위력 750", "+12% 가시 피해", "+15% 치유량 증가", "+10% 제압 피해"],
            JudgmentColor.JUNK, "바지", "전설", False
        ))
        cases.append((
            ["무거운 장갑", "선조 전설 장갑", "아이템 위력 800", "+15% 근거리 피해", "+12% 처치 시 생명력 회복", "+18% 제압 피해"],
            JudgmentColor.JUNK, "장갑", "전설", False
        ))
    # 3. 교체후보 - 12장
    for i in range(12):
        cases.append((
            ["번개의 고리", "선조 전설 반지", "아이템 위력 800", "★ +75.0% 지속 피해", "+45.0% 번개 피해", "+12.0% 공격 속도"],
            JudgmentColor.UPGRADE, "반지", "전설", False
        ))
    # 4. 위상 - 12장
    for i in range(12):
        cases.append((
            ["평범한 투구", "전설 투구", "아이템 위력 750", "+12% 가시 피해", "+15% 치유량 증가", "큰 폭풍 위상"],
            JudgmentColor.ASPECT, "투구", "전설", False
        ))
    # 5. 재료 - 12장
    for i in range(12):
        cases.append((
            ["바크 룬", "전설 룬", "소모품"],
            JudgmentColor.MATERIAL, "", "전설", False
        ))
    # 6. 잘린 이미지 -> 확인필요 - 12장
    for i in range(12):
        cases.append((
            ["미확인 장갑", "전설 장갑", "아이템 위력 800", "+60% 지속 피해"],
            JudgmentColor.REVIEW, "장갑", "전설", True
        ))
    return cases


def main() -> None:
    ocr = LocalKoreanOCR()
    engine = StashJudgeEngine(ROOT / "profiles" / "mekuna_shockuna_s16.yaml")
    cases = build_cases()

    total = len(cases)
    slot_ok = rarity_ok = judge_ok = keep_to_junk = junk_total = junk_hit = review_normal = 0
    times = []

    for lines, expected_color, expected_slot, expected_rarity, trunc in cases:
        img = render_tooltip(lines, truncated=trunc)
        rec_lines, conf, ms = ocr.recognize(img)
        times.append(ms)
        tooltip = parse_korean_tooltip(rec_lines, conf, line_confidences=ocr.last_line_confidences)
        res = engine.judge(tooltip)

        if not expected_slot or tooltip.slot == expected_slot:
            slot_ok += 1
        if tooltip.rarity == expected_rarity:
            rarity_ok += 1
        if res.color == expected_color:
            judge_ok += 1
        if expected_color in (JudgmentColor.KEEP, JudgmentColor.UPGRADE) and res.color == JudgmentColor.JUNK:
            keep_to_junk += 1
        if expected_color == JudgmentColor.JUNK:
            junk_total += 1
            if res.color == JudgmentColor.JUNK:
                junk_hit += 1
        if not trunc and res.color == JudgmentColor.REVIEW:
            review_normal += 1

    summary = {
        "total_images": total,
        "slot_accuracy_pct": round(slot_ok / total * 100, 1),
        "rarity_accuracy_pct": round(rarity_ok / total * 100, 1),
        "judgment_accuracy_pct": round(judge_ok / total * 100, 1),
        "keep_to_junk_errors": keep_to_junk,
        "junk_recall_pct": round(junk_hit / junk_total * 100, 1),
        "normal_review_pct": round(review_normal / (total - 12) * 100, 1),
        "avg_ocr_ms": round(sum(times) / len(times), 1),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
