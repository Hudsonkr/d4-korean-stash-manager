# 패치/점검 대응 빌드·아이템 프로필 업데이트 및 핫 리로드 모듈
from __future__ import annotations

import shutil
import urllib.request
from pathlib import Path
from typing import Tuple

import yaml


class ProfileUpdater:
    """로컬 YAML 프로필 재로드 및 공개 원격 YAML 업데이트를 처리한다."""

    def __init__(self, profile_path: Path) -> None:
        self.profile_path = profile_path

    def update_from_url(self, url: str, timeout: int = 10) -> Tuple[bool, str]:
        """공개 URL에서 YAML 프로필을 내려받아 검증 후 안전하게 교체한다."""
        url = url.strip()
        if not url.startswith(("https://", "http://")):
            return False, "올바른 HTTP/HTTPS URL이 아닙니다."

        try:
            req = urllib.request.Request(url, headers={"User-Agent": "D4-Korean-Stash-Manager/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8")

            parsed = yaml.safe_load(raw)
            if not isinstance(parsed, dict) or "priority_affixes" not in parsed:
                return False, "유효한 빌드 프로필 YAML 형식이 아닙니다."

            if self.profile_path.exists():
                backup_path = self.profile_path.with_suffix(".yaml.bak")
                shutil.copy2(self.profile_path, backup_path)

            self.profile_path.write_text(raw, encoding="utf-8")
            build_name = parsed.get("build_name", self.profile_path.stem)
            return True, f"업데이트 완료: {build_name}"
        except Exception as exc:
            return False, f"업데이트 실패: {exc}"
