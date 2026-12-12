# 애플리케이션 전역 설정 관리
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Tuple


@dataclass
class AppConfig:
    """사용자 설정 및 런타임 파라미터."""
    active_build: str = "mekuna_shockuna_s16"
    poll_interval_ms: int = 220
    ocr_min_confidence: float = 0.55
    cache_max_entries: int = 256
    overlay_opacity: float = 0.92
    overlay_offset_x: int = 24
    overlay_offset_y: int = 24
    hotkey_toggle: str = "F9"
    hotkey_pause: str = "F10"
    roi_width: int = 460
    roi_height: int = 720
    window_geometry: Tuple[int, int, int, int] = (80, 80, 520, 680)


def get_config_path() -> Path:
    return Path.cwd() / "config.json"


def load_config() -> AppConfig:
    path = get_config_path()
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return AppConfig(**{k: v for k, v in data.items() if k in AppConfig.__dataclass_fields__})
        except Exception:
            pass
    return AppConfig()


def save_config(cfg: AppConfig) -> None:
    path = get_config_path()
    path.write_text(json.dumps(asdict(cfg), ensure_ascii=False, indent=2), encoding="utf-8")
