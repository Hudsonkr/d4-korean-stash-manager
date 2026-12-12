# 실제 게임 툴팁 오판 원인 분석용 로컬 진단 저장기
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List

import cv2
import numpy as np

from src.models.item import ItemTooltip, JudgmentResult
from src.version_info import BUILD_TIMESTAMP, GIT_COMMIT, OCR_MODEL_VERSION, PROFILE_VERSION


class DiagnosticRecorder:
    """마우스오버 시 캡처/OCR/파싱/판정 14개 항목을 로컬 diagnostics/에 저장한다."""

    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir or (Path.cwd() / "diagnostics")
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self._recorded_hashes: set[str] = set()

    def record(
        self,
        img_hash: str,
        roi_raw: np.ndarray,
        tooltip_crop: np.ndarray,
        ocr_input: np.ndarray,
        ocr_detail: List[Dict[str, Any]],
        tooltip: ItemTooltip,
        result: JudgmentResult,
    ) -> Path | None:
        if not img_hash or img_hash in self._recorded_hashes:
            return None

        entry_dir = self.base_dir / img_hash[:16]
        if entry_dir.exists():
            self._recorded_hashes.add(img_hash)
            return None

        entry_dir.mkdir(parents=True, exist_ok=True)
        self._recorded_hashes.add(img_hash)

        cv2.imwrite(str(entry_dir / "1_roi_raw.png"), roi_raw)
        cv2.imwrite(str(entry_dir / "2_tooltip_crop.png"), tooltip_crop)
        cv2.imwrite(str(entry_dir / "3_ocr_input.png"), ocr_input)

        matched_set = set(result.matched_affixes)
        unmatched = [a for a in tooltip.affixes if a not in matched_set]

        payload = {
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "image_hash": img_hash,
            "ocr_raw_lines": [d["text"] for d in ocr_detail],
            "ocr_lines_detail": ocr_detail,
            "name": tooltip.name,
            "rarity": tooltip.rarity,
            "slot": tooltip.slot,
            "is_ancestral": tooltip.is_ancestral,
            "item_power": tooltip.item_power,
            "greater_affixes": tooltip.greater_affixes,
            "affixes": tooltip.affixes,
            "affix_values": tooltip.affix_values,
            "skill_ranks": tooltip.skill_ranks,
            "unmatched_affixes": unmatched,
            "matched_affixes": result.matched_affixes,
            "judgment_color": result.color.value,
            "judgment_reason": result.reason,
            "build_info": {
                "build_timestamp": BUILD_TIMESTAMP,
                "git_commit": GIT_COMMIT,
                "ocr_model": OCR_MODEL_VERSION,
                "profile_version": PROFILE_VERSION,
            },
        }
        (entry_dir / "report.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return entry_dir
