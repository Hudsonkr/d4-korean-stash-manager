# 애플리케이션 진입점 및 백그라운드 감시 루프
from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import QApplication, QMessageBox

from src.config import load_config
from src.diagnostics import DiagnosticRecorder
from src.judge.engine import StashJudgeEngine
from src.models.item import JudgmentResult
from src.perception.capture import ScreenCapturer, compute_image_hash, get_cursor_pos
from src.perception.ocr_engine import LocalKoreanOCR
from src.perception.parser import parse_korean_tooltip
from src.ui.main_window import MainWindow
from src.ui.overlay import ClickThroughOverlay
from src.updater import ProfileUpdater
from src.version_info import BUILD_TIMESTAMP, GIT_COMMIT, OCR_MODEL_VERSION, PROFILE_VERSION


def resource_path(rel_path: str) -> Path:
    """PyInstaller 단일 실행 파일(_MEIPASS) 및 개발 환경 경로를 모두 지원한다."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / rel_path


class MonitorWorker(QThread):
    """마우스오버 툴팁 감지 -> OCR -> 판정 파이프라인 워커."""

    judgment_ready = pyqtSignal(object, int, int, float)
    judgment_cleared = pyqtSignal()

    def __init__(self, profile_path: Path, poll_ms: int = 220, min_conf: float = 0.55) -> None:
        super().__init__()
        self.poll_ms = poll_ms
        self.active = False
        self._stop_flag = False
        self.capturer = ScreenCapturer()
        self.ocr = LocalKoreanOCR()
        self.judge = StashJudgeEngine(profile_path, min_confidence=min_conf)
        self.diag = DiagnosticRecorder()
        self._last_hash = ""

    def set_active(self, active: bool) -> None:
        self.active = active

    def clear_cache(self) -> None:
        self.ocr.clear_cache()
        self._last_hash = ""

    def reload_profile(self) -> None:
        self.judge.reload()
        self.clear_cache()

    def stop(self) -> None:
        self._stop_flag = True

    def run(self) -> None:
        while not self._stop_flag:
            if not self.active:
                self._last_hash = ""
                time.sleep(0.1)
                continue

            img, (cx, cy) = self.capturer.capture_tooltip_roi()
            if img is None or not self.capturer.has_tooltip_box(img):
                self._last_hash = ""
                self.judgment_cleared.emit()
                time.sleep(self.poll_ms / 1000.0)
                continue

            img_hash = compute_image_hash(img)
            if img_hash == self._last_hash:
                time.sleep(self.poll_ms / 1000.0)
                continue

            self._last_hash = img_hash
            cached = self.ocr.get_cached(img_hash)
            if cached is not None:
                self.judgment_ready.emit(cached, cx, cy, 0.0)
                time.sleep(self.poll_ms / 1000.0)
                continue

            lines, conf, elapsed_ms = self.ocr.recognize(img)
            if not lines:
                self._last_hash = ""
                self.judgment_cleared.emit()
                time.sleep(self.poll_ms / 1000.0)
                continue

            # OCR 실행 중 마우스가 다른 장비로 이동했으면 이전 결과 폐기
            nx, ny = get_cursor_pos()
            if abs(nx - cx) > 24 or abs(ny - cy) > 24:
                self._last_hash = ""
                self.judgment_cleared.emit()
                continue

            tooltip = parse_korean_tooltip(
                lines,
                conf,
                img_hash,
                line_confidences=self.ocr.last_line_confidences,
            )
            result: JudgmentResult = self.judge.judge(tooltip)
            self.diag.record(
                img_hash=img_hash,
                roi_raw=self.capturer.last_roi_raw if self.capturer.last_roi_raw is not None else img,
                tooltip_crop=img,
                ocr_input=self.ocr.last_ocr_input if self.ocr.last_ocr_input is not None else img,
                ocr_detail=self.ocr.last_ocr_detail,
                tooltip=tooltip,
                result=result,
            )
            logging.info(
                "OCR(%.0fms, conf=%.2f) slot=%s rarity=%s affixes=%s -> %s (%s) | raw=%s",
                elapsed_ms,
                conf,
                tooltip.slot,
                tooltip.rarity,
                tooltip.affixes,
                result.color.value,
                result.reason,
                " / ".join(lines[:6]),
            )
            self.ocr.put_cache(img_hash, result)
            self.judgment_ready.emit(result, cx, cy, elapsed_ms)

            time.sleep(self.poll_ms / 1000.0)


def main() -> int:
    log_dir = Path.cwd() / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=str(log_dir / "d4_stash_manager.log"),
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        encoding="utf-8",
    )
    cfg = load_config()
    profile_path = resource_path(f"profiles/{cfg.active_build}.yaml")

    app = QApplication(sys.argv)
    window = MainWindow()
    overlay = ClickThroughOverlay(opacity=cfg.overlay_opacity)

    try:
        worker = MonitorWorker(profile_path, cfg.poll_interval_ms, cfg.ocr_min_confidence)
    except Exception as exc:
        QMessageBox.critical(window, "초기화 실패", str(exc))
        return 1
    updater = ProfileUpdater(profile_path)

    def _handle_reload() -> None:
        worker.reload_profile()
        window.append_info("로컬 빌드 프로필을 새로고침하고 OCR 캐시를 초기화했습니다.")

    def _handle_url_update(url: str) -> None:
        ok, msg = updater.update_from_url(url)
        if ok:
            worker.reload_profile()
        window.append_info(msg)

    worker.judgment_ready.connect(lambda res, x, y, ms: (overlay.show_judgment(res, x, y), window.append_result(res, ms)))
    worker.judgment_cleared.connect(overlay.hide)
    window.toggle_monitoring.connect(worker.set_active)
    window.toggle_monitoring.connect(lambda active: overlay.hide() if not active else None)
    window.clear_cache_requested.connect(worker.clear_cache)
    window.reload_profile_requested.connect(_handle_reload)
    window.update_profile_url_requested.connect(_handle_url_update)

    worker.start()
    window.append_info(
        f"버전: {GIT_COMMIT} | 빌드: {BUILD_TIMESTAMP} | 모델: {OCR_MODEL_VERSION} | 프로필: {PROFILE_VERSION}"
    )
    window.show()
    exit_code = app.exec()
    worker.stop()
    worker.wait(1500)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
