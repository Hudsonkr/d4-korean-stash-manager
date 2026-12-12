# RapidOCR 기반 로컬 한국어 OCR 엔진 및 이미지 해시 캐시
from __future__ import annotations

import time
import sys
from pathlib import Path
from collections import OrderedDict
from typing import List, Tuple

import cv2
import numpy as np
from rapidocr_onnxruntime import RapidOCR

from src.models.item import JudgmentResult


class LocalKoreanOCR:
    """오프라인 RapidOCR 래퍼 및 해시 캐시."""

    def __init__(self, cache_max_entries: int = 256) -> None:
        root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
        model = root / "models" / "korean_rec.onnx"
        keys = root / "models" / "korean_dict.txt"
        if not model.is_file() or not keys.is_file():
            raise RuntimeError("한국어 OCR 모델/사전 누락: models/korean_rec.onnx, korean_dict.txt")
        # Pin a mutually compatible model/dictionary pair at packaging time.
        # Never silently fall back to the default recognition model.
        self._ocr = RapidOCR(rec_model_path=str(model), rec_keys_path=str(keys))
        self._cache: OrderedDict[str, JudgmentResult] = OrderedDict()
        self._cache_max = cache_max_entries
        self.last_line_confidences: List[float] = []
        self.last_ocr_input: np.ndarray | None = None
        self.last_ocr_detail: List[dict] = []

    def get_cached(self, img_hash: str) -> JudgmentResult | None:
        if img_hash in self._cache:
            self._cache.move_to_end(img_hash)
            res = self._cache[img_hash]
            res.cached = True
            return res
        return None

    def put_cache(self, img_hash: str, result: JudgmentResult) -> None:
        if not img_hash:
            return
        self._cache[img_hash] = result
        self._cache.move_to_end(img_hash)
        while len(self._cache) > self._cache_max:
            self._cache.popitem(last=False)

    def clear_cache(self) -> None:
        self._cache.clear()

    def recognize(self, img: np.ndarray) -> Tuple[List[str], float, float]:
        """이미지에서 텍스트 라인 목록, 평균 신뢰도, 소요 시간(ms)을 반환한다."""
        t0 = time.perf_counter()
        # 대비 향상을 위해 가벼운 샤프닝/리사이즈 없이 원본 또는 1.2x 업스케일
        if img.shape[1] < 400:
            img = cv2.resize(img, None, fx=1.25, fy=1.25, interpolation=cv2.INTER_CUBIC)
        self.last_ocr_input = img.copy()

        result, _ = self._ocr(img)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        if not result:
            self.last_line_confidences = []
            self.last_ocr_detail = []
            return [], 0.0, elapsed_ms

        lines: List[str] = []
        scores: List[float] = []
        details: List[dict] = []
        for item in sorted(result, key=lambda r: (min(p[1] for p in r[0]), min(p[0] for p in r[0]))):
            # RapidOCR item: [box, text, confidence]
            if len(item) >= 3:
                text = str(item[1]).strip()
                conf = float(item[2])
                if text:
                    lines.append(text)
                    scores.append(conf)
                    details.append({"box": item[0], "text": text, "confidence": round(conf, 4)})

        self.last_line_confidences = scores
        self.last_ocr_detail = details
        avg_conf = sum(scores) / len(scores) if scores else 0.0
        return lines, avg_conf, elapsed_ms
