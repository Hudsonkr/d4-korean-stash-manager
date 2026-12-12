# mss 기반 마우스 주변 툴팁 영역 캡처 및 이미지 해시 생성
from __future__ import annotations

import ctypes
import hashlib
from typing import Optional, Tuple

import cv2
import mss
import numpy as np


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def get_cursor_pos() -> Tuple[int, int]:
    """현재 마우스 커서 좌표를 반환한다."""
    pt = POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
    return int(pt.x), int(pt.y)


def compute_image_hash(img: np.ndarray) -> str:
    """동일 픽셀 확인용 해시."""
    # 판정 캐시는 근사 이미지가 아닌 동일 픽셀에만 재사용한다.
    h = hashlib.blake2b(digest_size=24)
    h.update(str((img.shape, img.dtype)).encode("ascii"))
    h.update(np.ascontiguousarray(img).tobytes())
    return h.hexdigest()


class ScreenCapturer:
    """게임 화면에서 마우스오버 툴팁 후보 영역을 캡처한다."""

    def __init__(self, roi_width: int = 480, roi_height: int = 960) -> None:
        self.roi_width = roi_width
        self.roi_height = roi_height
        self._sct = None
        self.last_roi_raw: Optional[np.ndarray] = None

    def capture_tooltip_roi(self, cursor_xy: Optional[Tuple[int, int]] = None) -> Tuple[Optional[np.ndarray], Tuple[int, int]]:
        """커서 좌측 또는 우측의 툴팁 예상 영역을 캡처한다."""
        cx, cy = cursor_xy if cursor_xy else get_cursor_pos()
        # mss의 Windows 핸들은 실제 캡처 스레드에서 생성한다.
        if self._sct is None:
            self._sct = mss.mss()
        monitor = next((m for m in self._sct.monitors[1:]
                        if m["left"] <= cx < m["left"] + m["width"]
                        and m["top"] <= cy < m["top"] + m["height"]), None)
        if monitor is None:
            return None, (cx, cy)
        mon_w, mon_h = monitor["width"], monitor["height"]
        mon_l, mon_t = monitor["left"], monitor["top"]

        width = min(self.roi_width, mon_w)
        height = min(self.roi_height, mon_h)

        # D4 창고/소지품 툴팁은 커서 좌측 또는 우측에 표시됨: 두 후보를 모두 검사
        candidates = []
        right_left = min(mon_l + mon_w - width, cx + 16)
        left_left = max(mon_l, cx - width - 12)
        order = [left_left, right_left] if (cx - mon_l > mon_w * 0.55) else [right_left, left_left]
        top = max(mon_t, min(mon_t + mon_h - height, cy - height // 2))

        for cand_left in order:
            region = {
                "left": int(cand_left),
                "top": int(top),
                "width": int(width),
                "height": int(height),
            }
            raw = self._sct.grab(region)
            img = np.array(raw, dtype=np.uint8)[:, :, :3]
            if self.has_tooltip_box(img):
                self.last_roi_raw = img.copy()
                return self.crop_tooltip_box(img), (cx, cy)

        return None, (cx, cy)

    @staticmethod
    def crop_tooltip_box(img: np.ndarray) -> np.ndarray:
        """어두운 툴팁 배경의 외곽선 경계를 찾아 불필요한 여백을 제거한다."""
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        mask = (gray < 52).astype(np.uint8) * 255
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return img
        largest = max(contours, key=cv2.contourArea)
        if cv2.contourArea(largest) < (img.shape[0] * img.shape[1] * 0.12):
            return img
        x, y, w, h = cv2.boundingRect(largest)
        pad = 4
        x0 = max(0, x - pad)
        y0 = max(0, y - pad)
        x1 = min(img.shape[1], x + w + pad)
        y1 = min(img.shape[0], y + h + pad)
        return img[y0:y1, x0:x1]

    @staticmethod
    def has_tooltip_box(img: np.ndarray) -> bool:
        """어두운 툴팁 배경 비율과 대비를 통해 툴팁 존재 여부를 빠르게 판별한다."""
        if img is None or img.size == 0:
            return False
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        dark_ratio = float(np.mean(gray < 45))
        bright_ratio = float(np.mean(gray > 140))
        # 툴팁은 어두운 배경(35% 이상) 위에 밝은 텍스트(1% 이상)가 존재
        return dark_ratio > 0.35 and bright_ratio > 0.008
