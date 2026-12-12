# 6색 판정 엔진 및 한국어 툴팁 파서 단위 테스트
from pathlib import Path

from src.judge.engine import StashJudgeEngine
from src.models.item import JudgmentColor
from src.perception.parser import parse_korean_tooltip

PROFILE = Path(__file__).resolve().parent.parent / "profiles" / "mekuna_shockuna_s16.yaml"


def test_uncertain_ocr_never_junk():
    engine = StashJudgeEngine(PROFILE, min_confidence=0.55)
    tooltip = parse_korean_tooltip(["알 수 없는 글자", "+10% 이상한 옵션"], confidence=0.40)
    res = engine.judge(tooltip)
    assert res.color == JudgmentColor.REVIEW


def test_mythic_unique_is_keep():
    engine = StashJudgeEngine(PROFILE)
    tooltip = parse_korean_tooltip(["할리퀸 관모", "신화 고유 투구", "아이템 위력 800"], confidence=0.92)
    res = engine.judge(tooltip)
    assert res.color == JudgmentColor.KEEP


def test_mekuna_upgrade_item():
    engine = StashJudgeEngine(PROFILE)
    lines = [
        "선조 전설 장갑",
        "아이템 위력 800",
        "+15.0% 공격 속도",
        "+12.0% 지속 피해",
        "+85.0% 번개 피해",
        "+130 지능",
    ]
    tooltip = parse_korean_tooltip(lines, confidence=0.90)
    res = engine.judge(tooltip)
    assert res.color == JudgmentColor.UPGRADE


def test_material_item():
    engine = StashJudgeEngine(PROFILE)
    tooltip = parse_korean_tooltip(["바크 룬", "전설 룬"], confidence=0.95)
    res = engine.judge(tooltip)
    assert res.color == JudgmentColor.MATERIAL


def test_junk_unlocked_for_clear_non_build_item():
    engine = StashJudgeEngine(PROFILE)
    lines = [
        "전설 바지",
        "아이템 위력 750",
        "+12% 가시 피해",
        "+15% 치유량 증가",
        "+10% 제압 피해",
    ]
    tooltip = parse_korean_tooltip(lines, confidence=0.88)
    res = engine.judge(tooltip)
    assert res.color == JudgmentColor.JUNK

def test_dot_one_primary_is_keep():
    engine = StashJudgeEngine(PROFILE)
    item = parse_korean_tooltip(["장비 이름", "선조 전설 반지", "아이템 위력 800",
                                "+30% 지속 피해", "+15% 가시 피해"], 0.95)
    assert engine.judge(item).color == JudgmentColor.KEEP
    assert item.is_ancestral and item.rarity == "전설"
    assert item.greater_affixes == 0


def test_crit_only_is_not_keep():
    engine = StashJudgeEngine(PROFILE)
    item = parse_korean_tooltip(["장비 이름", "전설 반지", "아이템 위력 800",
                                "+10% 극대화 확률", "+50% 극대화 피해", "+15% 가시 피해"], 0.95)
    assert engine.judge(item).color == JudgmentColor.JUNK


def test_summon_text_does_not_make_equipment_material():
    item = parse_korean_tooltip(["장비 이름", "전설 장갑", "아이템 위력 800",
                                "소환 기술 피해 30% 증가"], 0.95)
    assert not item.is_material


def test_long_bullet_affix_is_not_aspect():
    item = parse_korean_tooltip(["장비 이름", "전설 장갑",
                                "• 취약 상태인 적에게 주는 피해가 30% 증가하는 속성"], 0.95)
    assert len(item.affixes) == 1
    assert not item.aspect_name


def test_distinct_damage_affixes_are_not_fuzzy_matched():
    engine = StashJudgeEngine(PROFILE)
    item = parse_korean_tooltip(["장비 이름", "전설 반지",
                                "+30% 냉기 피해", "+15% 화염 피해"], 0.95)
    assert not engine.judge(item).matched_affixes
