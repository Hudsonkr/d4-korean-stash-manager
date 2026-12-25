# 디아블로 4 원소술사 탈 라샤·명멸걸음 완전 전자동 매크로 GUI 애플리케이션

import ctypes
import datetime
import json
import math
import os
import re
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk
import winreg
import winsound
import mss
import numpy as np
import psutil
from pynput import keyboard, mouse


TAL_RASHA_INTERVAL = 7.0
STACK_REUSE_THRESHOLD = 7.2
MIN_INTERVAL = 0.05
KEY_TAP_HOLD = 0.040
SMART_SLEEP_STEP = 0.01
HOTKEY_DEBOUNCE = 0.15
MANUAL_MOVE_POST_DELAY = 0.25
# ponytail: 게임 쿨다운을 읽을 수 없어 고정값 사용. 재감 장비가 바뀌면 이 값만 조정
TELEPORT_COOLDOWN = 7.2

DEFAULT_CONFIG = {
    "use_tal_rasha": True,
    "use_telpo_rush": False,
    "use_manual_telpo": False,
    "use_walk_mode": False,
    "use_ball_lightning": False,
    "use_ball_flame": True,
    "use_enchant_ball_hydra": True,
    "use_enchant_ball_teleport": False,
    "use_force_move": True,
    "use_blizzard": True,
    "use_teleport": True,
    "use_evade": True,
    "use_ice_armor": True,
    "use_unstable": True,
    "use_hydra": True,
    "use_sound": True,
    "use_diag_log": True,
    "interval_blizzard": 0.30,
    "interval_ball": 0.18,
    "interval_ball_teleport": 2.0,
    "interval_hydra": 1.5,
    "interval_evade": 1.2,
    "interval_telpo": 0.55,
    "use_meteor": False,
    "meteor_teleport_mode": "auto",
    "meteor_cps": 4.0,
    "meteor_use_left": True,
    "meteor_use_right": True,
    "meteor_use_1": True,
    "meteor_use_2": True,
    "meteor_use_3": True,
    "meteor_use_4": True,
    "meteor_use_evade": True,
    "loot_mythic": True,
    "loot_unique": True,
    "loot_legendary": True,
    "loot_set": True,
    "loot_rare": False,
    "loot_magic": False,
    "loot_common": False,
    "loot_affix_only": False,
    "loot_auto_combat": False,
    "loot_w_hotkey": True,
    "auto_optimize_system": True,
}


def get_app_dir() -> str:
    """실행 환경(스크립트 또는 PyInstaller 단일 exe)에 맞는 기준 폴더를 반환한다."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def play_status_beep(running: bool) -> None:
    """시작(높은 음) 또는 정지(낮은 음) 상태 전환 시 짧은 비프음을 비동기로 재생한다."""
    if os.name != "nt":
        return
    freq = 880 if running else 440
    threading.Thread(
        target=lambda: winsound.Beep(freq, 60), daemon=True
    ).start()


def is_admin() -> bool:
    """Windows 관리자 권한 실행 여부를 확인한다."""
    if os.name != "nt":
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def load_config(config_path: str) -> dict:
    """config.json에서 설정을 불러오고 누락/오류 값은 기본값으로 보정한다."""
    cfg = dict(DEFAULT_CONFIG)
    if not os.path.exists(config_path):
        return cfg
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if not isinstance(raw, dict):
            return cfg
        for key, default_val in DEFAULT_CONFIG.items():
            if key not in raw:
                continue
            if isinstance(default_val, bool):
                val_raw = raw[key]
                if isinstance(val_raw, bool):
                    cfg[key] = val_raw
                elif isinstance(val_raw, str):
                    cfg[key] = val_raw.strip().lower() in ("true", "1", "yes")
                else:
                    cfg[key] = bool(val_raw)
            elif isinstance(default_val, str):
                val = str(raw[key]).strip()
                if key == "meteor_teleport_mode" and val in ("auto", "manual"):
                    cfg[key] = val
            else:
                try:
                    if isinstance(raw[key], bool):
                        continue
                    val = float(raw[key])
                    if math.isfinite(val) and val >= MIN_INTERVAL:
                        cfg[key] = val
                except (TypeError, ValueError):
                    pass
    except Exception:
        return dict(DEFAULT_CONFIG)
    return cfg


def save_config(config_path: str, cfg: dict) -> None:
    """현재 설정을 config.json에 안전하게 저장한다."""
    tmp_path = config_path + ".tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        os.replace(tmp_path, config_path)
    except Exception:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


KST_TZ = datetime.timezone(datetime.timedelta(hours=9))

SKILL_META_BALL = {
    "1": ("순간이동", "방화", 2000),
    "2": ("얼음 갑옷", "서리", 9750),
    "3": ("화염 보호막", "감전", 9750),
    "4": ("구상 번개", "감전", None),
    "Button.left": ("히드라", "서리", 1500),
    "Button.right": ("불안정한 전류", "감전", 7000),
    "Key.space": ("피하기", "기동력", None),
}

SKILL_META_BLIZZARD = {
    "1": ("순간이동", "방화", 7000),
    "2": ("얼음 갑옷", "서리", 7000),
    "3": ("사역마", "방화", 7000),
    "4": ("눈보라", "감전", None),
    "Button.left": ("히드라", "서리", 7000),
    "Button.right": ("불안정한 전류", "감전", 7000),
    "Key.space": ("피하기", "기동력", None),
}


class DiagnosticLogger:
    """매크로 실행 진단용 JSONL 이벤트, 관찰 CSV 템플릿, 종료 요약 보고서를 안전하게 기록한다."""

    MAX_FILE_BYTES = 5 * 1024 * 1024

    def __init__(self, base_dir: str | None = None):
        self.base_dir = base_dir or get_app_dir()
        self.logs_dir = os.path.join(self.base_dir, "logs")
        self._lock = threading.Lock()
        self._active_session = None
        self._start_mono = 0.0
        self._start_kst = ""
        self._mode = ""
        self._events_path = ""
        self._obs_path = ""
        self._summary_path = ""
        self._event_file = None
        self._bytes_written = 0
        self._truncated = False
        self._dropped_events = 0
        self._last_sent_mono: dict[str, float] = {}
        self._stats: dict[str, dict] = {}
        self._blocked_count = 0
        self._error_count = 0
        self.last_error = ""

    @staticmethod
    def _now_kst_iso() -> str:
        return datetime.datetime.now(KST_TZ).isoformat(timespec="milliseconds")

    @staticmethod
    def resolve_mode(cfg: dict) -> str:
        if cfg.get("use_meteor"):
            return "meteor"
        if cfg.get("use_ball_lightning"):
            return "ball_lightning"
        if cfg.get("use_walk_mode"):
            return "blizzard_walk"
        if cfg.get("use_telpo_rush"):
            return "blizzard_telpo_rush"
        if cfg.get("use_manual_telpo"):
            return "blizzard_manual_telpo"
        return "blizzard_auto"

    @staticmethod
    def resolve_skill_meta(key_str: str, mode: str, cfg: dict) -> tuple[str, str, int | None]:
        table = SKILL_META_BALL if mode == "ball_lightning" else SKILL_META_BLIZZARD
        skill, elem, fixed_ms = table.get(key_str, (key_str, "UNKNOWN", None))
        if fixed_ms is not None:
            return skill, elem, fixed_ms
        if key_str == "4":
            sec = cfg.get("interval_ball" if mode == "ball_lightning" else "interval_blizzard", 0.25)
            return skill, elem, int(round(float(sec) * 1000))
        if key_str == "Key.space":
            return skill, elem, int(round(float(cfg.get("interval_evade", 1.6)) * 1000))
        return skill, elem, None

    def start_session(self, session_id: int, cfg: dict) -> None:
        if not cfg.get("use_diag_log", True):
            return
        with self._lock:
            self._close_locked()
            try:
                os.makedirs(self.logs_dir, exist_ok=True)
                stamp = datetime.datetime.now(KST_TZ).strftime("%Y%m%d_%H%M%S")
                prefix = os.path.join(self.logs_dir, f"{stamp}_s{session_id}")
                self._events_path = f"{prefix}_events.jsonl"
                self._obs_path = f"{prefix}_observations.csv"
                self._summary_path = f"{prefix}_summary.md"
                self._active_session = session_id
                self._start_mono = time.monotonic()
                self._start_kst = self._now_kst_iso()
                self._mode = self.resolve_mode(cfg)
                self._bytes_written = 0
                self._truncated = False
                self._dropped_events = 0
                self._last_sent_mono.clear()
                self._stats.clear()
                self._blocked_count = 0
                self._error_count = 0
                self.last_error = ""

                self._event_file = open(self._events_path, "a", encoding="utf-8")
                with open(self._obs_path, "w", encoding="utf-8", newline="") as f:
                    f.write("timestamp_kst,elapsed_ms,skill,cast_observed,tooltip_cooldown_s,stack_observed,evidence_ref,note\n")

                start_meta = (
                    f"force_move={bool(cfg.get('use_force_move'))},"
                    f"ball={cfg.get('interval_ball')},"
                    f"bliz={cfg.get('interval_blizzard')}"
                )
                self._write_event_locked(
                    session_id=session_id,
                    mode=self._mode,
                    event_type="SESSION_START",
                    skill="",
                    element="",
                    configured_interval_ms=None,
                    observed_input_interval_ms=None,
                    dispatch_result="NONE",
                    reason="USER_START",
                    evidence_ref=start_meta,
                )
            except Exception as exc:
                self.last_error = f"로그 시작 실패: {type(exc).__name__}"
                self._close_locked()

    def log_event(
        self,
        session_id: int,
        event_type: str,
        skill: str = "",
        element: str = "",
        configured_interval_ms: int | None = None,
        dispatch_result: str = "NONE",
        reason: str = "",
        cast_observed=None,
        stack_observed=None,
        evidence_ref: str = "",
    ) -> None:
        with self._lock:
            if self._active_session != session_id or self._event_file is None:
                return
            try:
                now_mono = time.monotonic()
                observed_ms = None
                if event_type == "INPUT_SENT" and skill:
                    prev = self._last_sent_mono.get(skill)
                    if prev is not None:
                        observed_ms = round((now_mono - prev) * 1000.0, 2)
                    self._last_sent_mono[skill] = now_mono
                    st = self._stats.setdefault(
                        skill,
                        {
                            "element": element,
                            "configured_ms": configured_interval_ms,
                            "count": 0,
                            "intervals": [],
                        },
                    )
                    st["count"] += 1
                    if observed_ms is not None:
                        st["intervals"].append(observed_ms)
                elif event_type == "INPUT_BLOCKED":
                    self._blocked_count += 1
                elif event_type in ("INPUT_ERROR", "ERROR"):
                    self._error_count += 1

                self._write_event_locked(
                    session_id=session_id,
                    mode=self._mode,
                    event_type=event_type,
                    skill=skill,
                    element=element,
                    configured_interval_ms=configured_interval_ms,
                    observed_input_interval_ms=observed_ms,
                    dispatch_result=dispatch_result,
                    reason=reason,
                    cast_observed=cast_observed,
                    stack_observed=stack_observed,
                    evidence_ref=evidence_ref,
                    now_mono=now_mono,
                )
            except Exception as exc:
                self.last_error = f"로그 기록 실패: {type(exc).__name__}"

    def _write_event_locked(
        self,
        session_id: int,
        mode: str,
        event_type: str,
        skill: str,
        element: str,
        configured_interval_ms: int | None,
        observed_input_interval_ms: float | None,
        dispatch_result: str,
        reason: str,
        cast_observed=None,
        stack_observed=None,
        evidence_ref: str = "",
        now_mono: float | None = None,
    ) -> None:
        if self._event_file is None:
            return
        if self._bytes_written >= self.MAX_FILE_BYTES and event_type != "SESSION_STOP":
            self._truncated = True
            self._dropped_events += 1
            return
        cur = time.monotonic() if now_mono is None else now_mono
        rec = {
            "session_id": session_id,
            "timestamp_kst": self._now_kst_iso(),
            "elapsed_ms": round((cur - self._start_mono) * 1000.0, 2),
            "mode": mode,
            "event_type": event_type,
            "skill": skill,
            "element": element,
            "configured_interval_ms": configured_interval_ms,
            "observed_input_interval_ms": observed_input_interval_ms,
            "dispatch_result": dispatch_result,
            "reason": reason,
            "cast_observed": cast_observed,
            "stack_observed": stack_observed,
            "evidence_ref": evidence_ref,
        }
        line = json.dumps(rec, ensure_ascii=False) + "\n"
        self._event_file.write(line)
        self._event_file.flush()
        self._bytes_written += len(line.encode("utf-8"))

    def stop_session(self, session_id: int, reason: str = "USER_STOP") -> None:
        with self._lock:
            if self._active_session != session_id:
                return
            try:
                self._write_event_locked(
                    session_id=session_id,
                    mode=self._mode,
                    event_type="SESSION_STOP",
                    skill="",
                    element="",
                    configured_interval_ms=None,
                    observed_input_interval_ms=None,
                    dispatch_result="NONE",
                    reason=reason,
                )
                self._write_summary_locked(session_id, reason)
            except Exception as exc:
                self.last_error = f"요약 저장 실패: {type(exc).__name__}"
            finally:
                self._close_locked()

    def _write_summary_locked(self, session_id: int, reason: str) -> None:
        if not self._summary_path:
            return
        lines = [
            f"# 매크로 실행 진단 요약 (세션 {session_id})",
            "",
            f"- 모드: `{self._mode}`",
            f"- 시작 시각(KST): `{self._start_kst}`",
            f"- 종료 시각(KST): `{self._now_kst_iso()}`",
            f"- 정지 사유: `{reason}`",
            f"- 입력 차단 횟수: `{self._blocked_count}`",
            f"- 입력 오류 횟수: `{self._error_count}`",
            f"- 로그 절단 여부: `{'YES (누락 ' + str(self._dropped_events) + '건)' if self._truncated else 'NO'}`",
            "- 통계 기준: `OS 입력 전송 완료 시각 기준` (게임 내 실제 시전·버프 시각과 별개)",
            "- 관찰된 기술 성공률: `UNKNOWN` (수동 관찰 기록 없음 · `cast_observed=null`)",
            "- 탈 라샤 3중첩 유지율: `UNKNOWN` (수동 관찰 기록 없음 · `stack_observed=null`)",
            "- 탈 라샤 효과 시간 기준 분리: 고유 반지 8초 / 부적 2세트 6초 / 부적 3세트 12초",
            "",
            "## 기술별 입력 통계 (OS 입력 전송 기준 · 실제 발동과 별개)",
            "",
            "| 기술 | 원소 | 입력 횟수 | 설정 간격(ms) | 실측 평균(ms) | 최소(ms) | 최대(ms) |",
            "|---|---|---:|---:|---:|---:|---:|",
        ]
        for skill, st in self._stats.items():
            ivs = st["intervals"]
            avg_s = f"{sum(ivs)/len(ivs):.1f}" if ivs else "-"
            min_s = f"{min(ivs):.1f}" if ivs else "-"
            max_s = f"{max(ivs):.1f}" if ivs else "-"
            cfg_ms = str(st["configured_ms"]) if st["configured_ms"] is not None else "-"
            lines.append(f"| {skill} | {st['element']} | {st['count']} | {cfg_ms} | {avg_s} | {min_s} | {max_s} |")
        with open(self._summary_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    def _close_locked(self) -> None:
        if self._event_file is not None:
            try:
                self._event_file.flush()
                self._event_file.close()
            except Exception:
                pass
            self._event_file = None
        self._active_session = None


class MacroEngine:
    """세션 토큰(session_id) 기반 스레드 격리와 탈 라샤 3중첩 유지 로직을 담당하는 매크로 엔진."""

    def __init__(self, initial_config: dict, log_base_dir: str | None = None):
        self.kb = keyboard.Controller()
        self.ms = mouse.Controller()

        self.input_lock = threading.Lock()
        self.state_lock = threading.Lock()

        self._config = dict(initial_config)
        self.running = False
        self.session_id = 0
        self._alive = True
        self.logger = DiagnosticLogger(log_base_dir)
        self._stop_reason = "USER_STOP"

        self.last_valid_stack_time = 0.0
        self.last_tal_rasha_time = 0.0
        self.element_last_sent = {"방화": 0.0, "서리": 0.0, "감전": 0.0}
        self._last_manual_trigger = 0.0
        self._last_manual_teleport = 0.0
        self._manual_move_at = 0.0
        self._manual_bliz_pending = False
        self._manual_key_held = False
        self._in_tal_rasha_cycle = False
        self._force_move_held = False

        self._worker = None
        self.looter = None

    def is_session_active(self, my_session: int) -> bool:
        with self.state_lock:
            return self._alive and self.running and self.session_id == my_session

    def is_running(self) -> bool:
        with self.state_lock:
            return self.running

    def update_config(self, new_config: dict) -> None:
        with self.state_lock:
            self._config.update(new_config)

    def get_config_snapshot(self) -> dict:
        with self.state_lock:
            return dict(self._config)

    def start_macro(self) -> int:
        """새 세션 토큰을 발급하고 전자동 전투 워커 스레드를 시작한다."""
        with self.state_lock:
            if not self._alive:
                return self.session_id
            prev_worker = self._worker
            self.running = False
            self.session_id += 1
            self.release_force_move()
        if prev_worker is not None and prev_worker.is_alive():
            prev_worker.join(timeout=0.3)
        with self.state_lock:
            if not self._alive:
                return self.session_id
            self.session_id += 1
            self.running = True
            self._last_manual_teleport = 0.0
            self._manual_move_at = 0.0
            self._manual_bliz_pending = False
            self._manual_key_held = False
            self._in_tal_rasha_cycle = False
            self.element_last_sent = {"방화": 0.0, "서리": 0.0, "감전": 0.0}
            my_session = self.session_id
            self._stop_reason = "LOOP_EXIT"
            cfg_snap = dict(self._config)

        self.logger.start_session(my_session, cfg_snap)
        worker = threading.Thread(
            target=self._combat_loop, args=(my_session,), daemon=True
        )
        with self.state_lock:
            self._worker = worker
        worker.start()
        if self.looter is not None:
            threading.Thread(
                target=self._combat_loot_loop, args=(my_session,), daemon=True
            ).start()
        return my_session

    def stop_macro(self, reason: str = "USER_STOP") -> int:
        """즉시 running을 해제하고 session_id를 증가시켜 이전 워커의 잔여 입력을 차단한다."""
        with self.state_lock:
            cur_session = self.session_id
            self._stop_reason = reason
            self.running = False
            self.session_id += 1
            self.release_force_move()
            new_session = self.session_id
        self.logger.stop_session(cur_session, reason)
        return new_session

    def shutdown(self) -> None:
        with self.state_lock:
            cur_session = self.session_id
            self._alive = False
            self.running = False
            self.session_id += 1
            self.release_force_move()
            worker = self._worker
        self.logger.stop_session(cur_session, "SHUTDOWN")
        if worker is not None and worker.is_alive():
            worker.join(timeout=0.5)

    def _is_game_foreground(self) -> bool:
        return self._is_diablo_foreground()

    @staticmethod
    def _is_diablo_foreground() -> bool:
        """Windows 포그라운드 창이 디아블로 IV인지 확인해 다른 창 오클릭을 방지한다."""
        if os.name != "nt":
            return True
        try:
            hwnd = ctypes.windll.user32.GetForegroundWindow()
            if not hwnd:
                return False
            buf = ctypes.create_unicode_buffer(256)
            ctypes.windll.user32.GetWindowTextW(hwnd, buf, 256)
            title = buf.value.lower()
            return ("diablo" in title) or ("디아블로" in title)
        except Exception:
            return False

    def _combat_loot_loop(self, my_session: int) -> None:
        """전투 매크로(F5) 실행 중 백그라운드로 바닥 아이템을 감지해 줍는다."""
        with mss.mss() as sct:
            mon = sct.monitors[1]
            left_off = mon["left"] + int(mon["width"] * 0.12)
            top_off = mon["top"] + int(mon["height"] * 0.10)
            region = {
                "left": left_off,
                "top": top_off,
                "width": int(mon["width"] * 0.76),
                "height": int(mon["height"] * 0.72),
            }
            while self.smart_sleep(0.9, my_session):
                cfg = self.get_config_snapshot()
                if not cfg.get("loot_auto_combat", True):
                    continue
                if self.looter is not None and self.looter.is_running():
                    continue
                if not self._is_diablo_foreground():
                    continue
                try:
                    shot = np.array(sct.grab(region))
                except Exception:
                    continue
                pt = AutoLooter._find_best_target(shot, cfg, left_off, top_off)
                if pt is None:
                    continue
                with self.input_lock:
                    if not self.is_session_active(my_session):
                        return
                    was_force_move = self._force_move_held
                    if was_force_move:
                        self.release_force_move()
                    try:
                        old_pos = self.ms.position
                    except Exception:
                        old_pos = None
                    try:
                        self.ms.position = pt
                        time.sleep(0.025)
                        self.ms.click(mouse.Button.left, 1)
                        time.sleep(0.025)
                        if old_pos is not None:
                            self.ms.position = old_pos
                    except Exception:
                        pass
                    finally:
                        if was_force_move and self.is_session_active(my_session):
                            self._sync_force_move(True)
                if not self.smart_sleep(0.4, my_session):
                    return

    def release_force_move(self) -> None:
        if self._force_move_held:
            self._force_move_held = False
            try:
                self.kb.release("=")
            except Exception:
                pass

    def _sync_force_move(self, enabled: bool) -> None:
        if enabled and not self._force_move_held:
            try:
                self.kb.press("=")
                self._force_move_held = True
            except Exception:
                pass
        elif not enabled and self._force_move_held:
            self.release_force_move()

    def smart_sleep(self, duration: float, my_session: int) -> bool:
        """0.01초 단위로 쪼개 대기하며 running 및 session_id 일치를 즉시 검사한다."""
        deadline = time.monotonic() + duration
        while True:
            if not self.is_session_active(my_session):
                return False
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return True
            time.sleep(min(SMART_SLEEP_STEP, remaining))

    def record_element_sent(self, elem: str) -> None:
        """지정된 원소(방화/서리/감전)의 최근 입력 시각을 기록한다."""
        if elem in ("방화", "서리", "감전"):
            with self.state_lock:
                self.element_last_sent[elem] = time.monotonic()

    def _record_key_element(self, key_str: str) -> None:
        cfg = self.get_config_snapshot()
        table = SKILL_META_BALL if cfg.get("use_ball_lightning") else SKILL_META_BLIZZARD
        _, elem, _ = table.get(key_str, (key_str, "UNKNOWN", None))
        self.record_element_sent(elem)

    def get_element_remaining(self, window_sec: float = 8.0) -> dict[str, float]:
        """OS 입력 전송 기준 각 원소(방화/서리/감전)의 8초 이내 남은 시간을 반환한다."""
        now = time.monotonic()
        with self.state_lock:
            snap = dict(self.element_last_sent)
        return {
            elem: max(0.0, window_sec - (now - ts)) if ts > 0.0 else 0.0
            for elem, ts in snap.items()
        }

    def _log_input_result(
        self, key_str: str, my_session: int, event_type: str, dispatch_result: str, reason: str = ""
    ) -> None:
        cfg = self.get_config_snapshot()
        mode = self.logger.resolve_mode(cfg)
        skill, elem, cfg_ms = self.logger.resolve_skill_meta(key_str, mode, cfg)
        if event_type == "INPUT_SENT":
            self.record_element_sent(elem)
        self.logger.log_event(
            session_id=my_session,
            event_type=event_type,
            skill=skill,
            element=elem,
            configured_interval_ms=cfg_ms,
            dispatch_result=dispatch_result,
            reason=reason,
        )

    def record_manual_key(self, key_str: str) -> None:
        """구상 번개 수동 1번 등 사용자가 직접 누른 키도 HUD 및 진단 로그에 반영한다."""
        with self.state_lock:
            if not self.running:
                return
            my_session = self.session_id
        self._log_input_result(key_str, my_session, "INPUT_SENT", "SENT", "MANUAL_KEY")

    def press_key(self, key, my_session: int) -> bool:
        """try...finally로 안전한 키 릴리즈를 보장하며 단일 키를 입력한다."""
        if not self.is_session_active(my_session):
            return False
        key_str = str(key)
        with self.input_lock:
            if not self.is_session_active(my_session):
                return False
            pressed = False
            try:
                self.kb.press(key)
                pressed = True
                time.sleep(KEY_TAP_HOLD)
            except Exception as exc:
                self._log_input_result(key_str, my_session, "INPUT_ERROR", "ERROR", type(exc).__name__)
                return False
            finally:
                if pressed:
                    self.kb.release(key)
        self._log_input_result(key_str, my_session, "INPUT_SENT", "SENT")
        return True

    def click_mouse(self, button: mouse.Button, my_session: int) -> bool:
        """try...finally로 안전한 버튼 릴리즈를 보장하며 마우스를 클릭한다."""
        if not self.is_session_active(my_session):
            return False
        btn_str = str(button)
        with self.input_lock:
            if not self.is_session_active(my_session):
                return False
            pressed = False
            try:
                self.ms.press(button)
                pressed = True
                time.sleep(KEY_TAP_HOLD)
            except Exception as exc:
                self._log_input_result(btn_str, my_session, "INPUT_ERROR", "ERROR", type(exc).__name__)
                return False
            finally:
                if pressed:
                    self.ms.release(button)
        self._log_input_result(btn_str, my_session, "INPUT_SENT", "SENT")
        return True

    def shift_click_mouse(self, button: mouse.Button, my_session: int) -> bool:
        """Shift를 누른 채 클릭해 이동 중에도 제자리 즉시 시전을 보장한다."""
        if not self.is_session_active(my_session):
            return False
        btn_str = str(button)
        with self.input_lock:
            if not self.is_session_active(my_session):
                return False
            shift_pressed = False
            btn_pressed = False
            try:
                self.kb.press(keyboard.Key.shift)
                shift_pressed = True
                self.ms.press(button)
                btn_pressed = True
                time.sleep(KEY_TAP_HOLD)
            except Exception as exc:
                self._log_input_result(btn_str, my_session, "INPUT_ERROR", "ERROR", type(exc).__name__)
                return False
            finally:
                if btn_pressed:
                    self.ms.release(button)
                if shift_pressed:
                    self.kb.release(keyboard.Key.shift)
        self._log_input_result(btn_str, my_session, "INPUT_SENT", "SENT")
        return True

    def manual_key_down(self) -> None:
        """누르고 있을 때 생기는 자동 반복을 무시해 물리 입력 1회당 1회만 전송한다."""
        if self._manual_key_held:
            return
        self._manual_key_held = True
        self.trigger_manual_alternate()

    def manual_key_up(self) -> None:
        self._manual_key_held = False

    def trigger_manual_alternate(self) -> None:
        """수동 텔포 모드에서 물리 1번 키 입력 시 1번 쿨다운이 지났으면 1번, 쿨다운 중이면 Space를 전송한다."""
        now = time.monotonic()
        with self.state_lock:
            if not self.running:
                return
            if now - self._last_manual_trigger < 0.12:
                return
            self._last_manual_trigger = now
            my_session = self.session_id
            if now - self._last_manual_teleport >= TELEPORT_COOLDOWN:
                target_key = "1"
                self._last_manual_teleport = now
            else:
                target_key = keyboard.Key.space
            self._manual_move_at = now
            self._manual_bliz_pending = True

        def _send_after_cycle() -> None:
            # 점화 사이클 도중에는 완료까지 잠시 대기해 스킬 연계를 끊지 않는다
            while self.is_session_active(my_session):
                with self.state_lock:
                    busy = self._in_tal_rasha_cycle
                if not busy:
                    break
                time.sleep(SMART_SLEEP_STEP)
            if self.press_key(target_key, my_session):
                with self.state_lock:
                    self._manual_move_at = time.monotonic()
                    self._manual_bliz_pending = True

        threading.Thread(target=_send_after_cycle, daemon=True).start()

    def _run_tal_rasha_cycle(
        self,
        my_session: int,
        include_teleport: bool,
        include_ice_armor: bool,
        include_hydra: bool,
        include_unstable: bool,
    ) -> bool:
        """
        실제 스킬 속성(1번 방화, 2·4번 서리, 우·좌클릭 감전) 기준 탈 라샤 3원소 점화 사이클.
        순서: [1번(순간이동·방화)] -> 3번(사역마) -> [2번(얼음갑옷·서리)] -> [4번(히드라·서리)] -> [우클릭(감전)] -> 좌클릭(눈보라·감전)
        마지막이 감전(눈보라)으로 끝나야 이후 눈보라 연타 시 탈 라샤 3중첩이 유지된다.
        """
        with self.state_lock:
            self._in_tal_rasha_cycle = True
        try:
            if include_teleport:
                if not self.press_key("1", my_session):
                    return False
                if not self.smart_sleep(0.10, my_session):
                    return False

            if not self.press_key("3", my_session):
                return False
            if not self.smart_sleep(0.09, my_session):
                return False

            if include_ice_armor:
                if not self.press_key("2", my_session):
                    return False
                if not self.smart_sleep(0.07, my_session):
                    return False

            if include_hydra:
                if not self.click_mouse(mouse.Button.left, my_session):
                    return False
                if not self.smart_sleep(0.10, my_session):
                    return False

            if include_unstable:
                if not self.click_mouse(mouse.Button.right, my_session):
                    return False
                if not self.smart_sleep(0.07, my_session):
                    return False

            if not self.press_key("4", my_session):
                return False

            now = time.monotonic()
            with self.state_lock:
                self.last_valid_stack_time = now
                self.last_tal_rasha_time = now
            return True
        finally:
            with self.state_lock:
                self._in_tal_rasha_cycle = False

    def _cycle_uses_teleport(self, cfg: dict) -> bool:
        """고속·산책 모드는 전용 루프가 1번을 관리하고, 수동 모드는 1번 쿨다운이 돌아왔을 때만 포함한다."""
        if cfg.get("use_telpo_rush") or cfg.get("use_walk_mode"):
            return False
        if cfg.get("use_manual_telpo"):
            now = time.monotonic()
            with self.state_lock:
                if now - self._last_manual_teleport >= TELEPORT_COOLDOWN:
                    self._last_manual_teleport = now
                    return True
            return False
        return bool(cfg["use_teleport"])

    def _walk_loop(self, my_session: int) -> None:
        """산책 모드: Shift 제자리 정지 없이 1틱당 최대 1스킬씩 분산 시전해 부드럽게 이동+사냥한다."""
        last_familiar = 0.0
        last_ice = 0.0
        last_hydra = 0.0
        last_unstable = 0.0
        last_teleport = 0.0
        last_evade = 0.0
        last_blizzard = 0.0

        while self.is_session_active(my_session):
            cfg = self.get_config_snapshot()
            self._sync_force_move(bool(cfg.get("use_force_move", False)))
            now = time.monotonic()
            acted = False

            walk_move_iv = max(0.35, float(cfg.get("interval_telpo", 0.55)))
            if now - last_evade >= walk_move_iv:
                if now - last_teleport >= TELEPORT_COOLDOWN:
                    if not self.press_key("1", my_session):
                        return
                    last_teleport = time.monotonic()
                    last_evade = last_teleport
                else:
                    if not self.press_key(keyboard.Key.space, my_session):
                        return
                    last_evade = time.monotonic()
                acted = True
            elif cfg["use_tal_rasha"] and (now - last_familiar >= 3.0):
                if not self.press_key("3", my_session):
                    return
                last_familiar = time.monotonic()
                acted = True
            elif cfg["use_tal_rasha"] and cfg["use_ice_armor"] and (now - last_ice >= 6.5):
                if not self.press_key("2", my_session):
                    return
                last_ice = time.monotonic()
                acted = True
            elif cfg["use_tal_rasha"] and cfg["use_hydra"] and (now - last_hydra >= 6.5):
                if not self.click_mouse(mouse.Button.left, my_session):
                    return
                last_hydra = time.monotonic()
                acted = True
            elif cfg["use_tal_rasha"] and cfg["use_unstable"] and (now - last_unstable >= 7.0):
                if not self.click_mouse(mouse.Button.right, my_session):
                    return
                last_unstable = time.monotonic()
                acted = True
            elif cfg["use_blizzard"] and (now - last_blizzard >= cfg["interval_blizzard"]):
                if not self.press_key("4", my_session):
                    return
                last_blizzard = time.monotonic()
                acted = True

            if not self.smart_sleep(0.06 if acted else 0.02, my_session):
                return

    def _ball_lightning_loop(self, my_session: int) -> None:
        """구상 번개 전용 루프: 4번(구상 번개) 독립 타이머 + 강제 이동(=) 지원."""
        last_teleport = 0.0
        last_flame = 0.0
        last_ice = 0.0
        last_hydra = 0.0
        last_unstable = 0.0
        last_evade = 0.0
        last_ball = 0.0

        while self.is_session_active(my_session):
            cfg = self.get_config_snapshot()
            self._sync_force_move(bool(cfg.get("use_force_move", False)))
            now = time.monotonic()

            ball_iv = float(cfg.get("interval_ball", 0.25))
            if cfg["use_blizzard"] and (now - last_ball >= ball_iv):
                if not self.press_key("4", my_session):
                    return
                last_ball = time.monotonic()

            ball_tp_iv = float(cfg.get("interval_ball_teleport", 2.0))
            if cfg["use_teleport"] and (now - last_teleport >= ball_tp_iv):
                if not self.press_key("1", my_session):
                    return
                last_teleport = time.monotonic()
            if cfg.get("use_ball_flame", True) and (now - last_flame >= 9.75):
                if not self.press_key("3", my_session):
                    return
                last_flame = time.monotonic()
            if cfg["use_ice_armor"] and (now - last_ice >= 9.75):
                if not self.press_key("2", my_session):
                    return
                last_ice = time.monotonic()
            hydra_iv = float(cfg.get("interval_hydra", 0.5))
            if cfg["use_hydra"] and (now - last_hydra >= hydra_iv):
                if not self.click_mouse(mouse.Button.left, my_session):
                    return
                last_hydra = time.monotonic()
            if cfg["use_unstable"] and (now - last_unstable >= 7.0):
                if not self.click_mouse(mouse.Button.right, my_session):
                    return
                last_unstable = time.monotonic()
            if cfg["use_evade"] and (now - last_evade >= cfg["interval_evade"]):
                if not self.press_key(keyboard.Key.space, my_session):
                    return
                last_evade = time.monotonic()

            if not self.smart_sleep(SMART_SLEEP_STEP, my_session):
                return

    def _auto_click_loop(self, my_session: int, prefix: str) -> None:
        """Auto Click 방식 공통 루프(체크된 키를 Click/s 속도로 단순 반복 입력)."""
        while self.is_session_active(my_session):
            cfg = self.get_config_snapshot()
            self._sync_force_move(bool(cfg.get("use_force_move", False)))
            cps = max(0.5, min(20.0, float(cfg.get(f"{prefix}_cps", 4.0))))
            cycle_delay = 1.0 / cps

            actions = [
                (f"{prefix}_use_left", "mouse", mouse.Button.left),
                (f"{prefix}_use_right", "mouse", mouse.Button.right),
                (f"{prefix}_use_1", "key", "1"),
                (f"{prefix}_use_2", "key", "2"),
                (f"{prefix}_use_3", "key", "3"),
                (f"{prefix}_use_4", "key", "4"),
                (f"{prefix}_use_evade", "key", keyboard.Key.space),
            ]
            t0 = time.monotonic()
            for use_key, kind, target in actions:
                if not self.is_session_active(my_session):
                    return
                if not cfg.get(use_key, False):
                    continue
                ok = (
                    self.click_mouse(target, my_session)
                    if kind == "mouse"
                    else self.press_key(target, my_session)
                )
                if not ok:
                    return
            elapsed = time.monotonic() - t0
            remain = max(SMART_SLEEP_STEP, cycle_delay - elapsed)
            if not self.smart_sleep(remain, my_session):
                return

    def _combat_loop(self, my_session: int) -> None:
        try:
            cfg = self.get_config_snapshot()
            if cfg.get("use_meteor"):
                self._auto_click_loop(my_session, "meteor")
                return
            if cfg.get("use_walk_mode"):
                self._walk_loop(my_session)
                return
            if cfg.get("use_ball_lightning"):
                self._ball_lightning_loop(my_session)
                return

            now = time.monotonic()
            with self.state_lock:
                last_stack = self.last_valid_stack_time
                last_tr = self.last_tal_rasha_time

            cfg = self.get_config_snapshot()

            # 스마트 탈 라샤 시작 판정: 7.2초 미만이면 기존 3중첩 유지로 간주해 점화 건너뛰기
            need_initial_ignition = cfg["use_tal_rasha"] and (
                last_stack == 0.0 or (now - last_stack >= STACK_REUSE_THRESHOLD)
            )

            last_evade = now - 999.0
            last_telpo = now - 999.0
            last_blizzard = now - 999.0

            if need_initial_ignition:
                include_tp = self._cycle_uses_teleport(cfg)
                if not self._run_tal_rasha_cycle(
                    my_session,
                    include_tp,
                    cfg["use_ice_armor"],
                    cfg["use_hydra"],
                    cfg["use_unstable"],
                ):
                    return
                done_at = time.monotonic()
                last_tr = done_at
                last_blizzard = done_at

            while self.is_session_active(my_session):
                cfg = self.get_config_snapshot()
                self._sync_force_move(bool(cfg.get("use_force_move", False)))
                now = time.monotonic()

                with self.state_lock:
                    last_tr = self.last_tal_rasha_time

                # 주기적 탈 라샤 3원소 자동 리프레시 (7.0초 간격)
                if cfg["use_tal_rasha"] and (now - last_tr >= TAL_RASHA_INTERVAL):
                    include_tp = self._cycle_uses_teleport(cfg)
                    if not self._run_tal_rasha_cycle(
                        my_session,
                        include_tp,
                        cfg["use_ice_armor"],
                        cfg["use_hydra"],
                        cfg["use_unstable"],
                    ):
                        return
                    done_at = time.monotonic()
                    last_blizzard = done_at
                    continue

                # 고속 텔포 모드: Space는 설정 간격, 1번은 충전 1회 회복 시간마다 Space 사이에 끼워 1충전을 남긴다
                if cfg.get("use_telpo_rush"):
                    telpo_iv = float(cfg.get("interval_telpo", 0.55))
                    if now - last_evade >= telpo_iv:
                        if not self.press_key(keyboard.Key.space, my_session):
                            return
                        last_evade = time.monotonic()
                        if not self.smart_sleep(0.04, my_session):
                            return
                    elif (
                        (now - last_evade >= telpo_iv * 0.45)
                        and (now - last_telpo >= TELEPORT_COOLDOWN)
                    ):
                        if not self.press_key("1", my_session):
                            return
                        last_telpo = time.monotonic()
                        if not self.smart_sleep(0.04, my_session):
                            return

                # Space: 피하기 (명멸걸음: 적 통과 시 궁극기 4.0초 감소, 무원소)
                elif (cfg["use_evade"] or cfg.get("use_ball_lightning")) and (
                    now - last_evade >= cfg["interval_evade"]
                ):
                    if not self.press_key(keyboard.Key.space, my_session):
                        return
                    last_evade = time.monotonic()
                    if not self.smart_sleep(0.04, my_session):
                        return

                # 마우스 좌클릭: 눈보라(감전 속성 — 탈 라샤 3중첩 갱신 및 이동)
                if cfg["use_blizzard"]:
                    with self.state_lock:
                        move_at = self._manual_move_at
                        pending_bliz = self._manual_bliz_pending
                    in_post_move = move_at > 0.0 and (
                        now - move_at < MANUAL_MOVE_POST_DELAY
                    )
                    if not in_post_move:
                        if pending_bliz or (
                            now - last_blizzard >= cfg["interval_blizzard"]
                        ):
                            if not self.press_key("4", my_session):
                                return
                            # 같은 원소 재시전은 탈 라샤 고리를 갱신하지 않으므로 중첩 시각은 사이클에서만 기록
                            last_blizzard = time.monotonic()
                            with self.state_lock:
                                if self._manual_move_at == move_at:
                                    self._manual_move_at = 0.0
                                    self._manual_bliz_pending = False

                if not self.smart_sleep(0.02, my_session):
                    return
        except Exception as exc:
            self.logger.log_event(
                session_id=my_session,
                event_type="ERROR",
                dispatch_result="ERROR",
                reason=type(exc).__name__,
            )
            with self.state_lock:
                if self.session_id == my_session:
                    self._stop_reason = f"ERROR:{type(exc).__name__}"
                    self.running = False
        finally:
            stop_reason = None
            with self.state_lock:
                if self.session_id == my_session:
                    self.running = False
                    stop_reason = self._stop_reason
                    self.release_force_move()
            if stop_reason is not None:
                self.logger.stop_session(my_session, stop_reason)


class AutoLooter:
    """화면의 바닥 아이템 이름표 색상 및 어픽스(★) 유무를 스캔해 자동으로 클릭해 줍는 공통 모듈."""

    def __init__(self, engine: "MacroEngine"):
        self.engine = engine
        self.lock = threading.Lock()
        self.running = False
        self.session_id = 0
        self._worker: threading.Thread | None = None
        self.kb = keyboard.Controller()
        self.ms = mouse.Controller()

    def is_running(self) -> bool:
        with self.lock:
            return self.running

    def start(self, on_done_cb=None) -> bool:
        with self.lock:
            if self.running:
                return False
            self.running = True
            self.session_id += 1
            sid = self.session_id

        def _worker():
            try:
                self._loot_loop(sid)
            finally:
                with self.lock:
                    if self.session_id == sid:
                        self.running = False
                if on_done_cb is not None:
                    on_done_cb()

        self._worker = threading.Thread(target=_worker, daemon=True)
        self._worker.start()
        return True

    def stop(self) -> None:
        with self.lock:
            self.running = False
            self.session_id += 1

    def _is_active(self, sid: int) -> bool:
        with self.lock:
            return self.running and self.session_id == sid

    @staticmethod
    def _find_best_target(bgra: np.ndarray, cfg: dict, left_off: int, top_off: int) -> tuple[int, int] | None:
        """화면 중앙 영역(2px 다운샘플)에서 체크된 등급·어픽스 조건에 맞는 가장 가까운 라벨 좌표를 찾는다."""
        # 2px 간격 다운샘플로 얇은 한글 글꼴 및 짧은 이름표(반지/바지/장갑 등)까지 정밀 인식
        sub = bgra[::2, ::2, :3]
        b = sub[:, :, 0].astype(np.int16)
        g = sub[:, :, 1].astype(np.int16)
        r = sub[:, :, 2].astype(np.int16)

        # 이름표 반투명 어두운 배경 확인용 (빛기둥 위 반투명 배경 포함해 < 80 허용)
        dark = (r < 80) & (g < 80) & (b < 80)
        h, w = r.shape
        # 3x3 최대 풀링으로 어두운 배경 인접 마스크 생성
        dark_near = np.zeros_like(dark)
        dark_near[1:-1, 1:-1] = (
            dark[:-2, :-2] | dark[:-2, 1:-1] | dark[:-2, 2:]
            | dark[1:-1, :-2] | dark[1:-1, 1:-1] | dark[1:-1, 2:]
            | dark[2:, :-2] | dark[2:, 1:-1] | dark[2:, 2:]
        )

        # 등급별 색상 마스크 (실제 디아블로4 바닥 이름표 실측 기반)
        masks: list[tuple[str, np.ndarray, bool]] = []
        if cfg.get("loot_mythic"):
            masks.append(("mythic", (r > 125) & (b > 160) & (g < 120) & ((b - g) > 55), True))
        if cfg.get("loot_set"):
            masks.append(("set", (g > 145) & (r < 145) & (b < 135) & ((g - r) > 30) & ((g - b) > 30), True))
        if cfg.get("loot_unique"):
            masks.append(("unique", (r > 175) & (g >= 135) & (g <= 205) & (b >= 60) & (b <= 150) & ((r - b) > 50), False))
        if cfg.get("loot_legendary"):
            masks.append(("legendary", (r > 175) & (g >= 75) & (g <= 165) & (b < 105) & ((r - b) > 75) & ((r - g) > 35), False))
        if cfg.get("loot_rare"):
            masks.append(("rare", (r > 185) & (g > 175) & (b < 105) & ((r - b) > 75), False))
        if cfg.get("loot_magic"):
            masks.append(("magic", (b > 175) & (r < 115) & (g < 175) & ((b - r) > 55), False))
        if cfg.get("loot_common"):
            masks.append(("common", (r > 185) & (g > 185) & (b > 185) & (np.abs(r - b) < 22), False))

        if not masks:
            return None

        affix_only = bool(cfg.get("loot_affix_only", False))
        bright_star = (r > 230) & (g > 220) & (b > 185)
        cx, cy = w // 2, h // 2
        best_dist = 1e9
        best_pt: tuple[int, int] | None = None

        # 8x20(16px x 40px) 블록 단위로 텍스트 라벨 군집 탐색
        bh, bw = 8, 20
        gh, gw = h // bh, w // bw

        for _name, mask, bypass_affix in masks:
            m = mask & dark_near
            if not np.any(m):
                continue
            trimmed = m[: gh * bh, : gw * bw].reshape(gh, bh, gw, bw)
            counts = trimmed.sum(axis=(1, 3))
            ys, xs = np.where(counts >= 8)
            for gy, gx in zip(ys, xs):
                if affix_only and not bypass_affix:
                    # 라벨 행 좌우 2블록 범위 내 밝은 ★ 아이콘 픽셀 확인
                    x0 = max(0, gx - 1) * bw
                    x1 = min(w, (gx + 3) * bw)
                    y0 = gy * bh
                    y1 = min(h, (gy + 1) * bh)
                    if int(bright_star[y0:y1, x0:x1].sum()) < 6:
                        continue
                px = gx * bw + bw // 2
                py = gy * bh + bh // 2
                dist = (px - cx) ** 2 + (py - cy) ** 2
                if dist < best_dist:
                    best_dist = dist
                    best_pt = (int(left_off + px * 2), int(top_off + py * 2))
        return best_pt

    def _tap_alt(self) -> None:
        try:
            self.kb.press(keyboard.Key.alt_l)
            time.sleep(0.05)
            self.kb.release(keyboard.Key.alt_l)
            time.sleep(0.08)
        except Exception:
            pass

    def _loot_loop(self, sid: int) -> None:
        # Alt 1회 입력으로 바닥 아이템 이름표 표시
        self._tap_alt()

        empty_streak = 0
        with mss.mss() as sct:
            mon = sct.monitors[1]
            left_off = mon["left"] + int(mon["width"] * 0.12)
            top_off = mon["top"] + int(mon["height"] * 0.10)
            region = {
                "left": left_off,
                "top": top_off,
                "width": int(mon["width"] * 0.76),
                "height": int(mon["height"] * 0.72),
            }
            for _ in range(30):
                if not self._is_active(sid):
                    return
                cfg = self.engine.get_config_snapshot()
                shot = np.array(sct.grab(region))
                pt = self._find_best_target(shot, cfg, left_off, top_off)
                if pt is None:
                    empty_streak += 1
                    if empty_streak == 1:
                        self._tap_alt()
                        continue
                    if empty_streak >= 3:
                        break
                    time.sleep(0.10)
                    continue
                empty_streak = 0
                try:
                    self.ms.position = pt
                    time.sleep(0.03)
                    self.ms.click(mouse.Button.left, 1)
                except Exception:
                    pass
                time.sleep(0.18)


class SystemOptimizer:
    """매크로 실행 시 Tailscale 중지 및 OS/프로세스 성능 최적화를 적용하고 종료 시 복원한다."""

    TAILSCALE_EXE = r"C:\Program Files\Tailscale\tailscale.exe"
    HIGH_PERF_GUID = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
    ULTIMATE_PERF_GUID = "6b53a823-9f3d-4210-b57d-9ae55b431f24"
    CREATE_NO_WINDOW = 0x08000000

    def __init__(self, state_path: str | None = None) -> None:
        self._lock = threading.Lock()
        self._applied = False
        self._tailscale_was_running = False
        self._prev_power_guid: str | None = None
        self._timer_1ms = False
        self._reg_backups: list[tuple[int, str, str, object]] = []
        self._state_path = state_path or os.path.join(get_app_dir(), "optimizer_backup.json")

    def _save_state_to_disk(self) -> None:
        try:
            payload = {
                "tailscale_was_running": self._tailscale_was_running,
                "prev_power_guid": self._prev_power_guid,
                "reg_backups": [
                    [rk, sk, nm, list(prev) if prev is not None else None]
                    for rk, sk, nm, prev in self._reg_backups
                ],
            }
            tmp = self._state_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self._state_path)
        except Exception:
            pass

    def _clear_state_on_disk(self) -> None:
        try:
            if os.path.exists(self._state_path):
                os.remove(self._state_path)
        except Exception:
            pass

    def _recover_if_dirty_locked(self) -> bool:
        """이전 실행이 비정상 종료되어 미복구 백업이 남아 있으면 먼저 복원한다."""
        if not os.path.exists(self._state_path):
            return False
        try:
            with open(self._state_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._tailscale_was_running = bool(data.get("tailscale_was_running", False))
            self._prev_power_guid = data.get("prev_power_guid")
            self._reg_backups = [
                (int(rk), str(sk), str(nm), tuple(prev) if prev is not None else None)
                for rk, sk, nm, prev in data.get("reg_backups", [])
            ]
            self._applied = True
            self._restore_locked()
            return True
        except Exception:
            self._clear_state_on_disk()
            return False

    def _set_reg_with_backup(
        self, root_key: int, subkey: str, name: str, value: object, reg_type: int
    ) -> bool:
        try:
            with winreg.CreateKeyEx(root_key, subkey, 0, winreg.KEY_READ | winreg.KEY_WRITE) as k:
                try:
                    prev_val, prev_type = winreg.QueryValueEx(k, name)
                    self._reg_backups.append((root_key, subkey, name, (prev_val, prev_type)))
                except FileNotFoundError:
                    self._reg_backups.append((root_key, subkey, name, None))
                winreg.SetValueEx(k, name, 0, reg_type, value)
            return True
        except Exception:
            return False

    def _restore_reg_backups(self) -> None:
        for root_key, subkey, name, prev in reversed(self._reg_backups):
            try:
                with winreg.OpenKey(root_key, subkey, 0, winreg.KEY_WRITE) as k:
                    if prev is None:
                        try:
                            winreg.DeleteValue(k, name)
                        except FileNotFoundError:
                            pass
                    else:
                        prev_val, prev_type = prev
                        winreg.SetValueEx(k, name, 0, prev_type, prev_val)
            except Exception:
                pass
        self._reg_backups.clear()

    def _apply_fastping_and_gamemode(self) -> list[str]:
        """패스트핑(TCPNoDelay/TcpAckFrequency/스로틀링 해제) 및 Windows 게임 모드를 적용한다."""
        tags: list[str] = []
        # 1) Windows 게임 모드 활성화
        gm_ok = self._set_reg_with_backup(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\GameBar",
            "AutoGameModeEnabled",
            1,
            winreg.REG_DWORD,
        )
        self._set_reg_with_backup(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\GameBar",
            "AllowAutoGameMode",
            1,
            winreg.REG_DWORD,
        )
        if gm_ok:
            tags.append("게임모드 ON")

        # 2) 패스트핑: 멀티미디어 네트워크 스로틀링 해제 + Games MMCSS GPU/CPU 최우선
        mm_profile = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile"
        fp_ok = self._set_reg_with_backup(
            winreg.HKEY_LOCAL_MACHINE, mm_profile, "NetworkThrottlingIndex", 0xFFFFFFFF, winreg.REG_DWORD
        )
        self._set_reg_with_backup(
            winreg.HKEY_LOCAL_MACHINE, mm_profile, "SystemResponsiveness", 0, winreg.REG_DWORD
        )
        games_key = mm_profile + r"\Tasks\Games"
        self._set_reg_with_backup(winreg.HKEY_LOCAL_MACHINE, games_key, "GPU Priority", 8, winreg.REG_DWORD)
        self._set_reg_with_backup(winreg.HKEY_LOCAL_MACHINE, games_key, "Priority", 6, winreg.REG_DWORD)
        self._set_reg_with_backup(winreg.HKEY_LOCAL_MACHINE, games_key, "Scheduling Category", "High", winreg.REG_SZ)

        # 3) 패스트핑: 활성 네트워크 인터페이스에 TcpAckFrequency=1, TCPNoDelay=1
        if_root = r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces"
        tcp_cnt = 0
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, if_root, 0, winreg.KEY_READ) as root_k:
                i = 0
                while True:
                    try:
                        sub_name = winreg.EnumKey(root_k, i)
                        i += 1
                    except OSError:
                        break
                    sub_path = f"{if_root}\\{sub_name}"
                    try:
                        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, sub_path, 0, winreg.KEY_READ) as sk:
                            has_ip = False
                            for ip_key in ("DhcpIPAddress", "IPAddress"):
                                try:
                                    val, _ = winreg.QueryValueEx(sk, ip_key)
                                    if val and str(val) not in ("0.0.0.0", "['0.0.0.0']"):
                                        has_ip = True
                                        break
                                except FileNotFoundError:
                                    pass
                        if has_ip:
                            ok1 = self._set_reg_with_backup(
                                winreg.HKEY_LOCAL_MACHINE, sub_path, "TcpAckFrequency", 1, winreg.REG_DWORD
                            )
                            ok2 = self._set_reg_with_backup(
                                winreg.HKEY_LOCAL_MACHINE, sub_path, "TCPNoDelay", 1, winreg.REG_DWORD
                            )
                            if ok1 or ok2:
                                tcp_cnt += 1
                    except Exception:
                        pass
        except Exception:
            pass
        if fp_ok or tcp_cnt:
            tags.append(f"패스트핑({tcp_cnt}NIC)")
        return tags

    def _run_silent(self, cmd: list[str], timeout: float = 6.0) -> tuple[int, str]:
        try:
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="ignore",
                timeout=timeout,
                creationflags=self.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            return res.returncode, (res.stdout or "") + (res.stderr or "")
        except Exception as exc:
            return -1, str(exc)

    def _is_tailscale_running(self) -> bool:
        rc, out = self._run_silent(["sc", "query", "Tailscale"], timeout=4.0)
        return rc == 0 and "RUNNING" in out.upper()

    def apply(self) -> str:
        """Tailscale 중지, 디아블로4·매크로 우선순위 상향, 1ms 타이머, 전원 계획을 적용한다."""
        if os.name != "nt":
            return "Windows 전용 기능"
        with self._lock:
            self._recover_if_dirty_locked()
            notes: list[str] = []

            # 1) Tailscale 중지 (실행 중이던 경우만 기억해 종료 시 복구)
            if self._is_tailscale_running():
                if os.path.exists(self.TAILSCALE_EXE):
                    self._run_silent([self.TAILSCALE_EXE, "down"], timeout=5.0)
                rc, _ = self._run_silent(["net", "stop", "Tailscale"], timeout=8.0)
                if rc == 0 or not self._is_tailscale_running():
                    self._tailscale_was_running = True
                    notes.append("Tailscale 중지")
                else:
                    notes.append("Tailscale 중지 실패(권한 확인)")
            else:
                notes.append("Tailscale 이미 꺼짐")

            # 2) Diablo IV 및 매크로 CPU 우선순위 '보통 초과(Above Normal)' — 입력 훅 경합 방지
            boosted = 0
            prio = getattr(psutil, "ABOVE_NORMAL_PRIORITY_CLASS", psutil.HIGH_PRIORITY_CLASS)
            try:
                psutil.Process(os.getpid()).nice(prio)
            except Exception:
                pass
            for proc in psutil.process_iter(["name"]):
                try:
                    pname = (proc.info.get("name") or "").lower()
                    if "diablo iv" in pname:
                        proc.nice(prio)
                        boosted += 1
                except Exception:
                    pass
            notes.append(f"D4 우선순위 보통초과({boosted})" if boosted else "D4 미실행(매크로 보통초과)")

            # 3) Windows 1ms 정밀 타이머 해상도
            if not self._timer_1ms:
                try:
                    if ctypes.windll.winmm.timeBeginPeriod(1) == 0:
                        self._timer_1ms = True
                        notes.append("1ms 타이머")
                except Exception:
                    pass

            # 4) 패스트핑 + Windows 게임 모드
            notes.extend(self._apply_fastping_and_gamemode())

            # 5) 전원 계획 확인(최고/고성능이 아니면 고성능으로 임시 전환)
            rc, out = self._run_silent(["powercfg", "/getactivescheme"], timeout=4.0)
            m = re.search(r"([0-9a-fA-F]{8}-[0-9a-fA-F-]{27})", out)
            if rc == 0 and m:
                cur_guid = m.group(1).lower()
                if cur_guid not in (self.HIGH_PERF_GUID, self.ULTIMATE_PERF_GUID):
                    rc_set, _ = self._run_silent(["powercfg", "/setactive", self.HIGH_PERF_GUID], timeout=4.0)
                    if rc_set == 0:
                        self._prev_power_guid = cur_guid
                        notes.append("전원 고성능")

            self._applied = True
            self._save_state_to_disk()
            return "최적화 적용: " + " · ".join(notes)

    def _restore_locked(self) -> None:
        if not self._applied:
            return
        if self._timer_1ms:
            try:
                ctypes.windll.winmm.timeEndPeriod(1)
            except Exception:
                pass
            self._timer_1ms = False
        if self._prev_power_guid:
            self._run_silent(["powercfg", "/setactive", self._prev_power_guid], timeout=4.0)
            self._prev_power_guid = None
        self._restore_reg_backups()
        if self._tailscale_was_running:
            self._run_silent(["net", "start", "Tailscale"], timeout=8.0)
            if os.path.exists(self.TAILSCALE_EXE):
                self._run_silent([self.TAILSCALE_EXE, "up"], timeout=6.0)
            self._tailscale_was_running = False
        self._applied = False
        self._clear_state_on_disk()

    def restore(self) -> None:
        """매크로 종료 시 1ms 타이머·전원 계획 및 Tailscale을 원래 상태로 복원한다."""
        if os.name != "nt":
            return
        with self._lock:
            self._restore_locked()


class StatusOverlay:
    """게임 화면 상단 중앙에 매크로 동작 상태와 입력 기준 탈 라샤 3원소 타이머를 클릭 투과로 표시하는 오버레이."""

    TRANSPARENT_KEY = "#010203"
    WIDTH = 330
    HEIGHT = 28

    def __init__(self, master: tk.Tk):
        self.win = tk.Toplevel(master)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=self.TRANSPARENT_KEY)
        if os.name == "nt":
            self.win.attributes("-transparentcolor", self.TRANSPARENT_KEY)

        screen_w = self.win.winfo_screenwidth()
        x = (screen_w - self.WIDTH) // 2
        y = 10
        self.win.geometry(f"{self.WIDTH}x{self.HEIGHT}+{x}+{y}")

        self.canvas = tk.Canvas(
            self.win,
            width=self.WIDTH,
            height=self.HEIGHT,
            bg=self.TRANSPARENT_KEY,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack()
        self.bg_rect = self.canvas.create_rectangle(
            1, 1, self.WIDTH - 1, self.HEIGHT - 1, fill="#111827", outline="#374151", width=1
        )
        self.dot = self.canvas.create_oval(
            7, 7, 21, 21, fill="#ef4444", outline="#7f1d1d", width=2
        )
        self.hud_text = self.canvas.create_text(
            28,
            14,
            anchor="w",
            text="[입력기준] 대기중 (화 - | 냉 - | 전 -)",
            fill="#9ca3af",
            font=("Malgun Gothic", 9, "bold"),
        )

        self.win.update_idletasks()
        self._make_click_through()

    def _make_click_through(self) -> None:
        if os.name != "nt":
            return
        try:
            hwnd = ctypes.windll.user32.GetParent(self.win.winfo_id())
            if not hwnd:
                hwnd = self.win.winfo_id()
            gwl_exstyle = -20
            ws_ex_layered = 0x00080000
            ws_ex_transparent = 0x00000020
            style = ctypes.windll.user32.GetWindowLongW(hwnd, gwl_exstyle)
            ctypes.windll.user32.SetWindowLongW(
                hwnd, gwl_exstyle, style | ws_ex_layered | ws_ex_transparent
            )
        except Exception:
            pass

    def set_running(self, running: bool, rem: dict[str, float] | None = None) -> None:
        if running:
            self.canvas.itemconfigure(self.dot, fill="#10b981", outline="#064e3b")
            if rem is not None:
                f_rem = rem.get("방화", 0.0)
                c_rem = rem.get("서리", 0.0)
                l_rem = rem.get("감전", 0.0)
                active_cnt = sum(1 for v in (f_rem, c_rem, l_rem) if v > 0.0)
                color = "#10b981" if active_cnt == 3 else ("#f59e0b" if active_cnt >= 1 else "#ef4444")
                self.canvas.itemconfigure(
                    self.hud_text,
                    text=f"[입력기준 {active_cnt}/3] 화 {f_rem:.1f}s | 냉 {c_rem:.1f}s | 전 {l_rem:.1f}s",
                    fill=color,
                )
        else:
            self.canvas.itemconfigure(self.dot, fill="#ef4444", outline="#7f1d1d")
            self.canvas.itemconfigure(
                self.hud_text,
                text="[입력기준] 대기중 (화 - | 냉 - | 전 -)",
                fill="#9ca3af",
            )

    def destroy(self) -> None:
        try:
            self.win.destroy()
        except Exception:
            pass


class MacroGUI:
    """디아블로 4 원소술사 탈 라샤·명멸걸음 매크로 다크 모던 GUI."""

    BG_MAIN = "#12141a"
    BG_CARD = "#1b1f29"
    BG_INPUT = "#252b38"
    BORDER = "#2e3546"
    FG_TEXT = "#eef2f7"
    FG_MUTED = "#94a3b8"
    ACCENT_GREEN = "#10b981"
    BG_GREEN = "#102a22"
    ACCENT_RED = "#ef4444"
    BG_RED = "#2b161b"
    ACCENT_AMBER = "#f59e0b"

    def __init__(self, root: tk.Tk):
        self.root = root
        self.config_path = os.path.join(get_app_dir(), "config.json")
        self.config = load_config(self.config_path)
        self.engine = MacroEngine(self.config)
        self.looter = AutoLooter(self.engine)
        self.engine.looter = self.looter
        self.optimizer = SystemOptimizer()
        self._closing = False
        self._last_f11_time = 0.0
        self._last_f12_time = 0.0
        self._last_f7_time = 0.0
        self._last_middle_time = 0.0
        self._last_tilde_time = 0.0

        self._setup_window()
        self._build_variables()
        self._build_ui()
        self.overlay = StatusOverlay(self.root)
        self._bind_hotkeys()
        self._update_status_ui(False)
        if self.config.get("auto_optimize_system", True):
            self._run_optimizer_async(True)

    def _run_optimizer_async(self, enable: bool) -> None:
        def _worker() -> None:
            if enable:
                msg = self.optimizer.apply()
                if not self._closing:
                    self.root.after(0, lambda: self.var_opt_status.set(msg))
            else:
                self.optimizer.restore()
                if not self._closing:
                    self.root.after(0, lambda: self.var_opt_status.set("최적화 해제 (Tailscale/전원 복원)"))

        threading.Thread(target=_worker, daemon=True).start()

    def _setup_window(self) -> None:
        self.root.title("D4 원소술사 · 탈 라샤 명멸걸음 매크로")
        self.root.configure(bg=self.BG_MAIN)
        self.root.resizable(False, False)
        self.root.attributes("-topmost", False)
        self.root.protocol("WM_DELETE_WINDOW", self.on_exit)

    def _build_variables(self) -> None:
        self.var_use_tal_rasha = tk.BooleanVar(value=self.config["use_tal_rasha"])
        self.var_use_telpo_rush = tk.BooleanVar(value=self.config["use_telpo_rush"])
        self.var_use_manual_telpo = tk.BooleanVar(value=self.config["use_manual_telpo"])
        self.var_use_walk_mode = tk.BooleanVar(value=self.config["use_walk_mode"])
        self.var_use_ball_lightning = tk.BooleanVar(value=self.config["use_ball_lightning"])
        self.var_use_ball_flame = tk.BooleanVar(value=self.config["use_ball_flame"])
        self.var_use_enchant_ball_hydra = tk.BooleanVar(
            value=self.config["use_enchant_ball_hydra"]
        )
        self.var_use_enchant_ball_teleport = tk.BooleanVar(
            value=self.config["use_enchant_ball_teleport"]
        )
        self.var_use_force_move = tk.BooleanVar(value=self.config["use_force_move"])
        self.var_use_blizzard = tk.BooleanVar(value=self.config["use_blizzard"])
        self.var_use_teleport = tk.BooleanVar(value=self.config["use_teleport"])
        self.var_use_evade = tk.BooleanVar(value=self.config["use_evade"])
        self.var_use_ice_armor = tk.BooleanVar(value=self.config["use_ice_armor"])
        self.var_use_unstable = tk.BooleanVar(value=self.config["use_unstable"])
        self.var_use_hydra = tk.BooleanVar(value=self.config["use_hydra"])
        self.var_use_sound = tk.BooleanVar(value=self.config["use_sound"])
        self.var_use_diag_log = tk.BooleanVar(value=self.config.get("use_diag_log", True))
        self.var_auto_optimize = tk.BooleanVar(value=self.config.get("auto_optimize_system", True))
        self.var_opt_status = tk.StringVar(value="")
        self.var_use_meteor = tk.BooleanVar(value=self.config["use_meteor"])
        self.var_meteor_teleport_mode = tk.StringVar(value=self.config["meteor_teleport_mode"])
        self.var_meteor_use_left = tk.BooleanVar(value=self.config["meteor_use_left"])
        self.var_meteor_use_right = tk.BooleanVar(value=self.config["meteor_use_right"])
        self.var_meteor_use_1 = tk.BooleanVar(value=self.config["meteor_use_1"])
        self.var_meteor_use_2 = tk.BooleanVar(value=self.config["meteor_use_2"])
        self.var_meteor_use_3 = tk.BooleanVar(value=self.config["meteor_use_3"])
        self.var_meteor_use_4 = tk.BooleanVar(value=self.config["meteor_use_4"])
        self.var_meteor_use_evade = tk.BooleanVar(value=self.config["meteor_use_evade"])

        self.var_loot_mythic = tk.BooleanVar(value=self.config["loot_mythic"])
        self.var_loot_unique = tk.BooleanVar(value=self.config["loot_unique"])
        self.var_loot_legendary = tk.BooleanVar(value=self.config["loot_legendary"])
        self.var_loot_set = tk.BooleanVar(value=self.config["loot_set"])
        self.var_loot_rare = tk.BooleanVar(value=self.config["loot_rare"])
        self.var_loot_magic = tk.BooleanVar(value=self.config["loot_magic"])
        self.var_loot_common = tk.BooleanVar(value=self.config["loot_common"])
        self.var_loot_affix_only = tk.BooleanVar(value=self.config["loot_affix_only"])
        self.var_loot_auto_combat = tk.BooleanVar(value=self.config["loot_auto_combat"])
        self.var_loot_w_hotkey = tk.BooleanVar(value=self.config["loot_w_hotkey"])

        self.var_int_blizzard = tk.StringVar(value=f"{self.config['interval_blizzard']}")
        self.var_int_ball = tk.StringVar(value=f"{self.config['interval_ball']}")
        self.var_int_ball_tp = tk.StringVar(value=f"{self.config['interval_ball_teleport']}")
        self.var_int_hydra = tk.StringVar(value=f"{self.config['interval_hydra']}")
        self.var_int_evade = tk.StringVar(value=f"{self.config['interval_evade']}")
        self.var_int_telpo = tk.StringVar(value=f"{self.config['interval_telpo']}")
        self.var_meteor_cps = tk.StringVar(value=f"{self.config['meteor_cps']}")

        self.var_validation_msg = tk.StringVar(value="")

        for var in (
            self.var_use_tal_rasha,
            self.var_use_telpo_rush,
            self.var_use_manual_telpo,
            self.var_use_walk_mode,
            self.var_use_ball_lightning,
            self.var_use_ball_flame,
            self.var_use_enchant_ball_hydra,
            self.var_use_enchant_ball_teleport,
            self.var_use_force_move,
            self.var_use_blizzard,
            self.var_use_teleport,
            self.var_use_evade,
            self.var_use_ice_armor,
            self.var_use_unstable,
            self.var_use_hydra,
            self.var_use_sound,
            self.var_use_diag_log,
            self.var_auto_optimize,
            self.var_use_meteor,
            self.var_meteor_use_left,
            self.var_meteor_use_right,
            self.var_meteor_use_1,
            self.var_meteor_use_2,
            self.var_meteor_use_3,
            self.var_meteor_use_4,
            self.var_meteor_use_evade,
            self.var_loot_mythic,
            self.var_loot_unique,
            self.var_loot_legendary,
            self.var_loot_set,
            self.var_loot_rare,
            self.var_loot_magic,
            self.var_loot_common,
            self.var_loot_affix_only,
            self.var_loot_auto_combat,
            self.var_loot_w_hotkey,
        ):
            var.trace_add("write", self._on_option_changed)

        for var in (
            self.var_int_blizzard,
            self.var_int_ball,
            self.var_int_ball_tp,
            self.var_int_hydra,
            self.var_int_evade,
            self.var_int_telpo,
            self.var_meteor_cps,
        ):
            var.trace_add("write", self._on_interval_changed)

        self._last_ui_running = False
        self.root.after(200, self._poll_engine_status)

    def _poll_engine_status(self) -> None:
        if self._closing:
            return
        cur_running = self.engine.is_running()
        if cur_running != self._last_ui_running:
            self._update_status_ui(cur_running)
        elif cur_running and hasattr(self, "overlay"):
            self.overlay.set_running(True, self.engine.get_element_remaining())
        if self.engine.logger.last_error and not self.var_validation_msg.get():
            self.var_validation_msg.set(self.engine.logger.last_error)
        self.root.after(200, self._poll_engine_status)

    def _open_logs_folder(self) -> None:
        logs_dir = self.engine.logger.logs_dir
        try:
            os.makedirs(logs_dir, exist_ok=True)
            if os.name == "nt":
                os.startfile(logs_dir)
        except Exception as exc:
            self.var_validation_msg.set(f"로그 폴더 열기 실패: {type(exc).__name__}")

    def _build_ui(self) -> None:
        outer = tk.Frame(self.root, bg=self.BG_MAIN, padx=16, pady=14)
        outer.pack(fill="both", expand=True)

        header = tk.Frame(outer, bg=self.BG_MAIN)
        header.pack(fill="x", pady=(0, 10))

        tk.Label(
            header,
            text="탈 라샤 · 명멸걸음 전자동 매크로",
            font=("Malgun Gothic", 13, "bold"),
            fg=self.FG_TEXT,
            bg=self.BG_MAIN,
        ).pack(anchor="w")

        admin_text = (
            "● 관리자 권한 실행 중 (입력 정상)"
            if is_admin()
            else "▲ 일반 권한 실행 중 (디아블로 4 입력을 위해 관리자 실행 권장)"
        )
        admin_color = self.ACCENT_GREEN if is_admin() else self.ACCENT_AMBER
        tk.Label(
            header,
            text=admin_text,
            font=("Malgun Gothic", 8),
            fg=admin_color,
            bg=self.BG_MAIN,
        ).pack(anchor="w", pady=(2, 0))

        self.status_frame = tk.Frame(
            outer,
            bg=self.BG_RED,
            highlightbackground=self.ACCENT_RED,
            highlightthickness=1,
            pady=10,
        )
        self.status_frame.pack(fill="x", pady=(0, 12))

        self.status_label = tk.Label(
            self.status_frame,
            text="■ 정지됨",
            font=("Malgun Gothic", 12, "bold"),
            fg=self.ACCENT_RED,
            bg=self.BG_RED,
        )
        self.status_label.pack()

        btn_row = tk.Frame(outer, bg=self.BG_MAIN)
        btn_row.pack(fill="x", pady=(0, 12))
        btn_row.columnconfigure((0, 1, 2), weight=1, uniform="btn")

        self.btn_start = tk.Button(
            btn_row,
            text="▶ 시작 (F11)",
            font=("Malgun Gothic", 10, "bold"),
            bg="#059669",
            fg="#ffffff",
            activebackground="#047857",
            activeforeground="#ffffff",
            relief="flat",
            cursor="hand2",
            pady=8,
            command=self.on_start,
        )
        self.btn_start.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.btn_stop = tk.Button(
            btn_row,
            text="⏸ 정지 (F12)",
            font=("Malgun Gothic", 10, "bold"),
            bg="#d97706",
            fg="#ffffff",
            activebackground="#b45309",
            activeforeground="#ffffff",
            relief="flat",
            cursor="hand2",
            pady=8,
            command=self.on_stop,
        )
        self.btn_stop.grid(row=0, column=1, sticky="ew", padx=3)

        self.btn_exit = tk.Button(
            btn_row,
            text="✖ 종료 (F8)",
            font=("Malgun Gothic", 10, "bold"),
            bg="#dc2626",
            fg="#ffffff",
            activebackground="#b91c1c",
            activeforeground="#ffffff",
            relief="flat",
            cursor="hand2",
            pady=8,
            command=self.on_exit,
        )
        self.btn_exit.grid(row=0, column=2, sticky="ew", padx=(6, 0))

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Dark.TNotebook", background=self.BG_MAIN, borderwidth=0)
        style.configure(
            "Dark.TNotebook.Tab",
            background=self.BG_INPUT,
            foreground=self.FG_MUTED,
            padding=(12, 6),
            font=("Malgun Gothic", 9, "bold"),
        )
        style.map(
            "Dark.TNotebook.Tab",
            background=[("selected", self.BG_CARD)],
            foreground=[("selected", self.FG_TEXT)],
        )

        self.notebook = ttk.Notebook(outer, style="Dark.TNotebook")
        self.notebook.pack(fill="x", pady=(0, 8))

        card = tk.Frame(
            self.notebook,
            bg=self.BG_CARD,
            highlightbackground=self.BORDER,
            highlightthickness=1,
            padx=12,
            pady=10,
        )
        ball_card = tk.Frame(
            self.notebook,
            bg=self.BG_CARD,
            highlightbackground=self.BORDER,
            highlightthickness=1,
            padx=12,
            pady=10,
        )
        meteor_card = tk.Frame(
            self.notebook,
            bg=self.BG_CARD,
            highlightbackground=self.BORDER,
            highlightthickness=1,
            padx=12,
            pady=10,
        )
        self.notebook.add(card, text="정전기 눈보라")
        self.notebook.add(ball_card, text="구상 번개")
        self.notebook.add(meteor_card, text="운석 낙하")
        if self.config.get("use_meteor"):
            self.notebook.select(meteor_card)
        elif self.config.get("use_ball_lightning"):
            self.notebook.select(ball_card)
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        tk.Label(
            card,
            text="정전기 눈보라 · 실행 간격 설정 (실행 중 즉시 반영)",
            font=("Malgun Gothic", 9, "bold"),
            fg=self.FG_MUTED,
            bg=self.BG_CARD,
        ).pack(anchor="w", pady=(0, 8))

        tk.Label(
            ball_card,
            text="구상 번개 · 1번 수동/자동 선택 가능 (실행 중 즉시 반영)",
            font=("Malgun Gothic", 9, "bold"),
            fg=self.FG_MUTED,
            bg=self.BG_CARD,
        ).pack(anchor="w", pady=(0, 8))
        self._add_fixed_row(
            ball_card,
            "구상번개 모드 활성화",
            self.var_use_ball_lightning,
            "구상번개 전용",
        )
        self._add_editable_row(
            ball_card,
            "1번 키: 순간이동 (방화 · 기본 2.0초 · 해제 시 수동)",
            self.var_use_teleport,
            self.var_int_ball_tp,
        )
        self._add_fixed_row(
            ball_card,
            "2번 키: 얼음 갑옷 (서리 · 9.75초)",
            self.var_use_ice_armor,
            "9.75초 (쿨 9.70초)",
        )
        self._add_fixed_row(
            ball_card,
            "3번 키: 화염 보호막 (감전 · 9.75초)",
            self.var_use_ball_flame,
            "9.75초 (쿨 9.70초)",
        )
        self._add_editable_row(
            ball_card,
            "4번 키: 구상 번개 (주력 · 기본 0.18초)",
            self.var_use_blizzard,
            self.var_int_ball,
        )
        self._add_editable_row(
            ball_card,
            "좌클릭: 히드라 (서리 · 기본 1.5초)",
            self.var_use_hydra,
            self.var_int_hydra,
        )
        self._add_fixed_row(
            ball_card,
            "우클릭: 불안정한 전류 (감전 · 7.0초 시도)",
            self.var_use_unstable,
            "쿨 60.64초",
        )
        self._add_fixed_row(
            ball_card,
            "마법부여: 구상/히드라 (피하기 자동 ON)",
            self.var_use_enchant_ball_hydra,
            "고단 · 자동 돌파",
        )
        self._add_fixed_row(
            ball_card,
            "마법부여: 구상/순간이동 (피하기 자동 OFF)",
            self.var_use_enchant_ball_teleport,
            "텔포 · 수동 Space",
        )
        self._add_editable_row(
            ball_card,
            "Space: 피하기 (자동 기본값)",
            self.var_use_evade,
            self.var_int_evade,
        )
        self._add_fixed_row(
            ball_card,
            "강제 이동 (= 키 자동 홀드 · 정지 시 즉시 해제)",
            self.var_use_force_move,
            "마우스 방향 전진",
        )
        self._add_fixed_row(
            ball_card,
            "효과음 알림 (시작 높은음 / 정지 낮은음)",
            self.var_use_sound,
            "비프음",
        )

        self._build_autoclick_tab(
            meteor_card,
            "운석 낙하 · Auto Click 방식 (체크된 키 단순 반복)",
            self.var_meteor_teleport_mode,
            lambda: self._on_autoclick_teleport_mode_changed("meteor"),
            self.var_meteor_use_left,
            self.var_meteor_use_right,
            self.var_meteor_use_1,
            self.var_meteor_use_2,
            self.var_meteor_use_3,
            self.var_meteor_use_4,
            self.var_meteor_use_evade,
            self.var_meteor_cps,
        )

        self._add_fixed_row(
            card,
            "탈 라샤 3중첩 자동 유지 (1→3→2→4→우→좌)",
            self.var_use_tal_rasha,
            f"{TAL_RASHA_INTERVAL}초 고정",
        )
        self._add_editable_row(
            card,
            "고속 텔포 모드 (Space + 1번 연속 순간이동)",
            self.var_use_telpo_rush,
            self.var_int_telpo,
        )
        self._add_fixed_row(
            card,
            "수동 텔포 모드 (1번 누르면 겹치지 않게 피하기 연계)",
            self.var_use_manual_telpo,
            "공격 자동 · 이동 수동",
        )
        self._add_fixed_row(
            card,
            "산책 모드 (` 키 시작·종료 · Shift 없는 부드러운 이동+공격)",
            self.var_use_walk_mode,
            "Shift 없는 산책",
        )
        self._add_editable_row(
            card,
            "좌클릭: 눈보라 (감전 유지 · 커서 이동)",
            self.var_use_blizzard,
            self.var_int_blizzard,
        )
        self._add_editable_row(
            card,
            "Space: 피하기 (명멸걸음 4.0초 쿨감)",
            self.var_use_evade,
            self.var_int_evade,
        )
        self._add_fixed_row(
            card,
            "1번 키: 순간이동 (방화 · 점화 시 시전)",
            self.var_use_teleport,
            f"점화 동시 ({TAL_RASHA_INTERVAL}초)",
        )
        self._add_fixed_row(
            card,
            "2번 키: 얼음 갑옷 (서리 · 점화 시 시전)",
            self.var_use_ice_armor,
            f"점화 동시 ({TAL_RASHA_INTERVAL}초)",
        )
        self._add_fixed_row(
            card,
            "4번 키: 히드라 (서리 · 점화 시 시전)",
            self.var_use_hydra,
            f"점화 동시 ({TAL_RASHA_INTERVAL}초)",
        )
        self._add_fixed_row(
            card,
            "강제 이동 (= 키 자동 홀드 · 정지 시 즉시 해제)",
            self.var_use_force_move,
            "마우스 방향 전진",
        )
        self._add_fixed_row(
            card,
            "효과음 알림 (시작 높은음 / 정지 낮은음)",
            self.var_use_sound,
            "비프음",
        )
        self._add_fixed_row(
            card,
            "우클릭: 불안정한 전류 (감전 · 점화 시 시전)",
            self.var_use_unstable,
            f"점화 동시 ({TAL_RASHA_INTERVAL}초)",
        )

        loot_card = tk.Frame(
            outer,
            bg=self.BG_CARD,
            highlightbackground=self.BORDER,
            highlightthickness=1,
            padx=12,
            pady=8,
        )
        loot_card.pack(fill="x", pady=(0, 6))

        loot_top = tk.Frame(loot_card, bg=self.BG_CARD)
        loot_top.pack(fill="x", pady=(0, 4))
        tk.Label(
            loot_top,
            text="공통 자동 줍기 (W 토글 · 디아블로 창 활성 시)",
            font=("Malgun Gothic", 9, "bold"),
            fg=self.FG_MUTED,
            bg=self.BG_CARD,
        ).pack(side="left")
        self.btn_loot = tk.Button(
            loot_top,
            text="자동 줍기 (W)",
            font=("Malgun Gothic", 8, "bold"),
            bg="#2563eb",
            fg="#ffffff",
            activebackground="#1d4ed8",
            activeforeground="#ffffff",
            relief="flat",
            cursor="hand2",
            padx=8,
            pady=2,
            command=self.on_loot_toggle,
        )
        self.btn_loot.pack(side="right")

        loot_auto_row = tk.Frame(loot_card, bg=self.BG_CARD)
        loot_auto_row.pack(fill="x", pady=(0, 4))
        self._create_checkbox(
            loot_auto_row,
            "전투 중 자동 줍기 (F5 상시 감시)",
            self.var_loot_auto_combat,
        ).pack(side="left", padx=(0, 10))
        self._create_checkbox(
            loot_auto_row,
            "W키 단축키 사용",
            self.var_loot_w_hotkey,
        ).pack(side="left")

        loot_grid = tk.Frame(loot_card, bg=self.BG_CARD)
        loot_grid.pack(fill="x")
        self._create_checkbox(loot_grid, "신화(보라)", self.var_loot_mythic).grid(row=0, column=0, sticky="w", padx=(0, 8))
        self._create_checkbox(loot_grid, "고유(금)", self.var_loot_unique).grid(row=0, column=1, sticky="w", padx=(0, 8))
        self._create_checkbox(loot_grid, "전설(주황)", self.var_loot_legendary).grid(row=0, column=2, sticky="w", padx=(0, 8))
        self._create_checkbox(loot_grid, "세트(초록)", self.var_loot_set).grid(row=0, column=3, sticky="w")
        self._create_checkbox(loot_grid, "희귀(노랑)", self.var_loot_rare).grid(row=1, column=0, sticky="w", padx=(0, 8))
        self._create_checkbox(loot_grid, "마법(파랑)", self.var_loot_magic).grid(row=1, column=1, sticky="w", padx=(0, 8))
        self._create_checkbox(loot_grid, "일반(흰)", self.var_loot_common).grid(row=1, column=2, sticky="w", padx=(0, 8))
        self._create_checkbox(loot_grid, "★ 어픽스만", self.var_loot_affix_only).grid(row=1, column=3, sticky="w")

        self.lbl_validation = tk.Label(
            outer,
            textvariable=self.var_validation_msg,
            font=("Malgun Gothic", 8),
            fg=self.ACCENT_RED,
            bg=self.BG_MAIN,
            height=1,
        )
        self.lbl_validation.pack(anchor="w", pady=(0, 4))

        footer = tk.Frame(outer, bg=self.BG_MAIN)
        footer.pack(fill="x")
        opt_bar = tk.Frame(footer, bg=self.BG_MAIN)
        opt_bar.pack(fill="x", pady=(0, 2))
        self._create_checkbox(
            opt_bar, "실행 시 Tailscale 중지 · 패스트핑 · 게임모드 최적화 (종료 시 복원)", self.var_auto_optimize
        ).pack(side="left")
        tk.Label(
            footer,
            textvariable=self.var_opt_status,
            font=("Malgun Gothic", 8),
            fg=self.ACCENT_GREEN,
            bg=self.BG_MAIN,
        ).pack(anchor="w", pady=(0, 2))
        diag_bar = tk.Frame(footer, bg=self.BG_MAIN)
        diag_bar.pack(fill="x", pady=(0, 4))
        self._create_checkbox(
            diag_bar, "진단 로그 기록 (logs/)", self.var_use_diag_log
        ).pack(side="left")
        tk.Button(
            diag_bar,
            text="로그 폴더 열기",
            font=("Malgun Gothic", 8, "bold"),
            fg=self.FG_TEXT,
            bg=self.BG_INPUT,
            activebackground=self.BG_CARD,
            activeforeground=self.FG_TEXT,
            relief="flat",
            padx=8,
            pady=2,
            cursor="hand2",
            command=self._open_logs_folder,
        ).pack(side="right")
        tk.Label(
            footer,
            text="※ ` 키 / 휠 클릭: 시작·중지 토글 · W 줍기 · F11/F12/F8 지원 · config.json 자동 저장",
            font=("Malgun Gothic", 8),
            fg=self.FG_MUTED,
            bg=self.BG_MAIN,
        ).pack(anchor="w")

    def _create_checkbox(
        self, parent: tk.Widget, text: str, var: tk.BooleanVar
    ) -> tk.Checkbutton:
        return tk.Checkbutton(
            parent,
            text=text,
            variable=var,
            font=("Malgun Gothic", 9),
            fg=self.FG_TEXT,
            bg=self.BG_CARD,
            activebackground=self.BG_CARD,
            activeforeground=self.FG_TEXT,
            selectcolor=self.BG_INPUT,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )

    def _add_fixed_row(
        self, parent: tk.Widget, label: str, var: tk.BooleanVar, badge: str
    ) -> None:
        row = tk.Frame(parent, bg=self.BG_CARD)
        row.pack(fill="x", pady=3)
        self._create_checkbox(row, label, var).pack(side="left")
        tk.Label(
            row,
            text=badge,
            font=("Malgun Gothic", 8),
            fg=self.FG_MUTED,
            bg=self.BG_INPUT,
            padx=8,
            pady=2,
        ).pack(side="right")

    def _add_editable_row(
        self,
        parent: tk.Widget,
        label: str,
        var_check: tk.BooleanVar,
        var_entry: tk.StringVar,
    ) -> None:
        row = tk.Frame(parent, bg=self.BG_CARD)
        row.pack(fill="x", pady=3)
        self._create_checkbox(row, label, var_check).pack(side="left")

        right = tk.Frame(row, bg=self.BG_CARD)
        right.pack(side="right")

        entry = tk.Entry(
            right,
            textvariable=var_entry,
            width=6,
            justify="right",
            font=("Consolas", 9),
            fg=self.FG_TEXT,
            bg=self.BG_INPUT,
            insertbackground=self.FG_TEXT,
            relief="flat",
            highlightbackground=self.BORDER,
            highlightthickness=1,
        )
        entry.pack(side="left", padx=(0, 4))
        entry.bind("<FocusOut>", self._normalize_entries)
        entry.bind("<Return>", self._normalize_entries)

        tk.Label(
            right,
            text="초",
            font=("Malgun Gothic", 9),
            fg=self.FG_MUTED,
            bg=self.BG_CARD,
        ).pack(side="left")

    def _build_autoclick_tab(
        self,
        parent_card: tk.Frame,
        title: str,
        var_mode: tk.StringVar,
        on_mode_cmd,
        var_left: tk.BooleanVar,
        var_right: tk.BooleanVar,
        var_1: tk.BooleanVar,
        var_2: tk.BooleanVar,
        var_3: tk.BooleanVar,
        var_4: tk.BooleanVar,
        var_evade: tk.BooleanVar,
        var_cps: tk.StringVar,
    ) -> None:
        """Auto Click 방식(체크박스 그리드 + Click/s + 순간이동 자동/수동) 탭 UI를 구성한다."""
        tk.Label(
            parent_card,
            text=title,
            font=("Malgun Gothic", 9, "bold"),
            fg=self.FG_MUTED,
            bg=self.BG_CARD,
        ).pack(anchor="w", pady=(0, 6))

        mode_row = tk.Frame(parent_card, bg=self.BG_CARD)
        mode_row.pack(fill="x", pady=(0, 6))
        tk.Radiobutton(
            mode_row,
            text="순간이동 자동 (1번 · 피하기 ON)",
            variable=var_mode,
            value="auto",
            font=("Malgun Gothic", 9, "bold"),
            fg=self.FG_TEXT,
            bg=self.BG_CARD,
            activebackground=self.BG_CARD,
            activeforeground=self.FG_TEXT,
            selectcolor=self.BG_INPUT,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
            command=on_mode_cmd,
        ).pack(side="left", padx=(0, 12))
        tk.Radiobutton(
            mode_row,
            text="순간이동 수동 (피하기 자동)",
            variable=var_mode,
            value="manual",
            font=("Malgun Gothic", 9, "bold"),
            fg=self.FG_TEXT,
            bg=self.BG_CARD,
            activebackground=self.BG_CARD,
            activeforeground=self.FG_TEXT,
            selectcolor=self.BG_INPUT,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
            command=on_mode_cmd,
        ).pack(side="left")

        grid_box = tk.Frame(
            parent_card,
            bg=self.BG_CARD,
            highlightbackground=self.BORDER,
            highlightthickness=1,
            padx=10,
            pady=8,
        )
        grid_box.pack(fill="x", pady=(0, 8))

        self._create_checkbox(grid_box, "L-click", var_left).grid(row=0, column=0, sticky="w", padx=(0, 12), pady=2)
        self._create_checkbox(grid_box, "1", var_1).grid(row=0, column=1, sticky="w", padx=(0, 12), pady=2)
        self._create_checkbox(grid_box, "3", var_3).grid(row=0, column=2, sticky="w", padx=(0, 12), pady=2)
        self._create_checkbox(grid_box, "Space", var_evade).grid(row=0, column=3, sticky="w", pady=2)

        self._create_checkbox(grid_box, "R-click", var_right).grid(row=1, column=0, sticky="w", padx=(0, 12), pady=2)
        self._create_checkbox(grid_box, "2", var_2).grid(row=1, column=1, sticky="w", padx=(0, 12), pady=2)
        self._create_checkbox(grid_box, "4", var_4).grid(row=1, column=2, sticky="w", padx=(0, 12), pady=2)

        cps_row = tk.Frame(parent_card, bg=self.BG_CARD)
        cps_row.pack(fill="x", pady=(0, 8))
        tk.Label(
            cps_row,
            text="Click",
            font=("Malgun Gothic", 9, "bold"),
            fg=self.FG_TEXT,
            bg=self.BG_CARD,
        ).pack(side="left", padx=(0, 6))
        cps_entry = tk.Entry(
            cps_row,
            textvariable=var_cps,
            width=6,
            justify="right",
            font=("Consolas", 9),
            fg=self.FG_TEXT,
            bg=self.BG_INPUT,
            insertbackground=self.FG_TEXT,
            relief="flat",
            highlightbackground=self.BORDER,
            highlightthickness=1,
        )
        cps_entry.pack(side="left", padx=(0, 6))
        cps_entry.bind("<FocusOut>", self._normalize_entries)
        cps_entry.bind("<Return>", self._normalize_entries)
        tk.Label(
            cps_row,
            text="/s  (마나 여유에 따라 3~5 조절 · 기본 4/s)",
            font=("Malgun Gothic", 9),
            fg=self.FG_MUTED,
            bg=self.BG_CARD,
        ).pack(side="left")

        self._add_fixed_row(
            parent_card,
            "강제 이동 (= 키 자동 홀드 · 정지 시 즉시 해제)",
            self.var_use_force_move,
            "마우스 방향 전진",
        )
        self._add_fixed_row(
            parent_card,
            "효과음 알림 (시작 높은음 / 정지 낮은음)",
            self.var_use_sound,
            "비프음",
        )

    def _on_autoclick_teleport_mode_changed(self, prefix: str) -> None:
        var_mode = getattr(self, f"var_{prefix}_teleport_mode")
        var_1 = getattr(self, f"var_{prefix}_use_1")
        var_evade = getattr(self, f"var_{prefix}_use_evade")
        mode = var_mode.get()
        self.config[f"{prefix}_teleport_mode"] = mode
        if mode == "manual":
            var_1.set(False)
            var_evade.set(True)
        else:
            var_1.set(True)
            var_evade.set(True)

    def _on_tab_changed(self, _event=None) -> None:
        if not hasattr(self, "notebook"):
            return
        idx = self.notebook.index(self.notebook.select())
        self.var_use_meteor.set(idx == 2)
        self.var_use_ball_lightning.set(idx == 1)

    def _on_option_changed(self, *_args) -> None:
        if getattr(self, "_syncing_mode", False):
            return
        prev_rush = bool(self.config.get("use_telpo_rush", False))
        prev_manual = bool(self.config.get("use_manual_telpo", False))
        prev_walk = bool(self.config.get("use_walk_mode", False))
        prev_ball = bool(self.config.get("use_ball_lightning", False))
        prev_enchant_hydra = bool(self.config.get("use_enchant_ball_hydra", True))
        prev_enchant_telpo = bool(self.config.get("use_enchant_ball_teleport", False))
        new_rush = self.var_use_telpo_rush.get()
        new_manual = self.var_use_manual_telpo.get()
        new_walk = self.var_use_walk_mode.get()
        new_ball = self.var_use_ball_lightning.get()
        new_enchant_hydra = self.var_use_enchant_ball_hydra.get()
        new_enchant_telpo = self.var_use_enchant_ball_teleport.get()

        if (
            new_rush != prev_rush
            or new_manual != prev_manual
            or new_walk != prev_walk
            or new_ball != prev_ball
            or new_enchant_hydra != prev_enchant_hydra
            or new_enchant_telpo != prev_enchant_telpo
        ):
            self._syncing_mode = True
            try:
                if new_rush and new_rush != prev_rush:
                    self.var_use_manual_telpo.set(False)
                    self.var_use_walk_mode.set(False)
                    self.var_use_ball_lightning.set(False)
                    new_manual = new_walk = new_ball = False
                    self.var_use_teleport.set(False)
                    self.var_use_evade.set(False)
                elif new_manual and new_manual != prev_manual:
                    self.var_use_telpo_rush.set(False)
                    self.var_use_walk_mode.set(False)
                    self.var_use_ball_lightning.set(False)
                    new_rush = new_walk = new_ball = False
                    self.var_use_teleport.set(False)
                    self.var_use_evade.set(False)
                elif new_walk and new_walk != prev_walk:
                    self.var_use_telpo_rush.set(False)
                    self.var_use_manual_telpo.set(False)
                    self.var_use_ball_lightning.set(False)
                    new_rush = new_manual = new_ball = False
                    self.var_use_teleport.set(False)
                    self.var_use_evade.set(False)
                elif new_ball and new_ball != prev_ball:
                    self.var_use_telpo_rush.set(False)
                    self.var_use_manual_telpo.set(False)
                    self.var_use_walk_mode.set(False)
                    new_rush = new_manual = new_walk = False
                    self.var_use_teleport.set(True)
                    self.var_use_evade.set(True)
                elif not new_rush and not new_manual and not new_walk and not new_ball:
                    self.var_use_teleport.set(True)
                    self.var_use_evade.set(True)

                if new_enchant_hydra != prev_enchant_hydra:
                    new_enchant_telpo = not new_enchant_hydra
                    self.var_use_enchant_ball_teleport.set(new_enchant_telpo)
                    self.var_use_evade.set(new_enchant_hydra)
                elif new_enchant_telpo != prev_enchant_telpo:
                    new_enchant_hydra = not new_enchant_telpo
                    self.var_use_enchant_ball_hydra.set(new_enchant_hydra)
                    self.var_use_evade.set(not new_enchant_telpo)
            finally:
                self._syncing_mode = False
        elif new_ball and not self.var_use_teleport.get() and not self.var_use_evade.get():
            self._syncing_mode = True
            try:
                self.var_use_evade.set(True)
            finally:
                self._syncing_mode = False

        self.config["use_tal_rasha"] = self.var_use_tal_rasha.get()
        self.config["use_telpo_rush"] = new_rush
        self.config["use_manual_telpo"] = new_manual
        self.config["use_walk_mode"] = new_walk
        self.config["use_ball_lightning"] = new_ball
        self.config["use_ball_flame"] = self.var_use_ball_flame.get()
        self.config["use_enchant_ball_hydra"] = new_enchant_hydra
        self.config["use_enchant_ball_teleport"] = new_enchant_telpo
        self.config["use_force_move"] = self.var_use_force_move.get()
        self.config["use_blizzard"] = self.var_use_blizzard.get()
        self.config["use_teleport"] = self.var_use_teleport.get()
        self.config["use_evade"] = self.var_use_evade.get()
        self.config["use_ice_armor"] = self.var_use_ice_armor.get()
        self.config["use_unstable"] = self.var_use_unstable.get()
        self.config["use_hydra"] = self.var_use_hydra.get()
        self.config["use_sound"] = self.var_use_sound.get()
        self.config["use_diag_log"] = self.var_use_diag_log.get()
        prev_opt = bool(self.config.get("auto_optimize_system", True))
        new_opt = self.var_auto_optimize.get()
        self.config["auto_optimize_system"] = new_opt
        if new_opt != prev_opt:
            self._run_optimizer_async(new_opt)
        self.config["use_meteor"] = self.var_use_meteor.get()
        self.config["meteor_teleport_mode"] = self.var_meteor_teleport_mode.get()
        self.config["meteor_use_left"] = self.var_meteor_use_left.get()
        self.config["meteor_use_right"] = self.var_meteor_use_right.get()
        self.config["meteor_use_1"] = self.var_meteor_use_1.get()
        self.config["meteor_use_2"] = self.var_meteor_use_2.get()
        self.config["meteor_use_3"] = self.var_meteor_use_3.get()
        self.config["meteor_use_4"] = self.var_meteor_use_4.get()
        self.config["meteor_use_evade"] = self.var_meteor_use_evade.get()
        self.config["loot_mythic"] = self.var_loot_mythic.get()
        self.config["loot_unique"] = self.var_loot_unique.get()
        self.config["loot_legendary"] = self.var_loot_legendary.get()
        self.config["loot_set"] = self.var_loot_set.get()
        self.config["loot_rare"] = self.var_loot_rare.get()
        self.config["loot_magic"] = self.var_loot_magic.get()
        self.config["loot_common"] = self.var_loot_common.get()
        self.config["loot_affix_only"] = self.var_loot_affix_only.get()
        self.config["loot_auto_combat"] = self.var_loot_auto_combat.get()
        self.config["loot_w_hotkey"] = self.var_loot_w_hotkey.get()
        self.engine.update_config(self.config)
        save_config(self.config_path, self.config)

    def _parse_interval(self, raw: str, key: str) -> bool:
        text = raw.strip()
        if not text:
            return False
        try:
            val = float(text)
        except ValueError:
            return False
        if val < MIN_INTERVAL:
            return False
        self.config[key] = round(val, 3)
        return True

    def _on_interval_changed(self, *_args) -> None:
        pairs = (
            (self.var_int_blizzard, "interval_blizzard"),
            (self.var_int_ball, "interval_ball"),
            (self.var_int_ball_tp, "interval_ball_teleport"),
            (self.var_int_hydra, "interval_hydra"),
            (self.var_int_evade, "interval_evade"),
            (self.var_int_telpo, "interval_telpo"),
            (self.var_meteor_cps, "meteor_cps"),
        )
        all_ok = all(self._parse_interval(v.get(), k) for v, k in pairs)

        if all_ok:
            self.var_validation_msg.set("")
            self.engine.update_config(self.config)
            save_config(self.config_path, self.config)
        else:
            self.var_validation_msg.set(
                f"입력 오류: 실행 간격은 {MIN_INTERVAL}초 이상의 숫자여야 합니다 (기존 유효값 유지)."
            )
            self.engine.update_config(self.config)

    def _normalize_entries(self, _event=None) -> None:
        """포커스 이탈 또는 엔터 시 잘못된 입력을 마지막 유효값으로 복원한다."""
        for v, k in (
            (self.var_int_blizzard, "interval_blizzard"),
            (self.var_int_ball, "interval_ball"),
            (self.var_int_ball_tp, "interval_ball_teleport"),
            (self.var_int_hydra, "interval_hydra"),
            (self.var_int_evade, "interval_evade"),
            (self.var_int_telpo, "interval_telpo"),
            (self.var_meteor_cps, "meteor_cps"),
        ):
            if not self._parse_interval(v.get(), k):
                v.set(f"{self.config[k]}")
        self.var_validation_msg.set("")

    def _bind_hotkeys(self) -> None:
        def _has_modifier_down() -> bool:
            if os.name != "nt":
                return False
            try:
                user32 = ctypes.windll.user32
                return any(
                    bool(user32.GetAsyncKeyState(mod_vk) & 0x8000)
                    for mod_vk in (0x11, 0x12, 0x5B, 0x5C)  # Ctrl, Alt, Win
                )
            except Exception:
                return False

        def _trigger_hotkey(vk: int) -> None:
            if self._closing:
                return
            now = time.monotonic()
            if vk == 0x7A:  # F11
                if now - self._last_f11_time < HOTKEY_DEBOUNCE:
                    return
                self._last_f11_time = now
                self.root.after(0, self.on_start)
            elif vk == 0x7B:  # F12
                if now - self._last_f12_time < HOTKEY_DEBOUNCE:
                    return
                self._last_f12_time = now
                self.root.after(0, self.on_stop)
            elif vk == 0x57:  # W (한글 IME 'ㅈ' 포함, 디아블로 창 활성 + 조합키 미입력 시)
                if not self.config.get("loot_w_hotkey", True):
                    return
                if _has_modifier_down():
                    return
                if not self.looter.is_running() and not MacroEngine._is_diablo_foreground():
                    return
                if now - self._last_f7_time < HOTKEY_DEBOUNCE:
                    return
                self._last_f7_time = now
                self.root.after(0, self.on_loot_toggle)
            elif vk == 0x77:  # F8
                self.root.after(0, self.on_exit)
            elif vk == 0xC0:  # ` / ~ (한글 IME 상태에서도 vkCode 0xC0로 동작)
                if now - self._last_tilde_time < HOTKEY_DEBOUNCE:
                    return
                self._last_tilde_time = now
                self.root.after(0, self.on_toggle)

        def on_press(key):
            if self._closing:
                return False
            try:
                if key == keyboard.Key.f11:
                    _trigger_hotkey(0x7A)
                elif key == keyboard.Key.f12:
                    _trigger_hotkey(0x7B)
                elif getattr(key, "vk", None) == 0x57 or getattr(key, "char", None) in ("w", "W", "ㅈ", "ㅉ"):
                    _trigger_hotkey(0x57)
                elif key == keyboard.Key.f8:
                    _trigger_hotkey(0x77)
                elif getattr(key, "vk", None) == 192 or getattr(key, "char", None) in ("`", "~"):
                    _trigger_hotkey(0xC0)
            except Exception:
                pass

        def win32_event_filter(msg, data):
            try:
                if msg in (0x0100, 0x0104) and not (data.flags & 0x10):
                    if data.vkCode in (0x57, 0x77, 0x7A, 0x7B, 0xC0):
                        _trigger_hotkey(data.vkCode)
                    elif (
                        data.vkCode == 0x31
                        and self.engine.is_running()
                        and self.config.get("use_ball_lightning")
                        and MacroEngine._is_diablo_foreground()
                    ):
                        # 구상 번개 수동 1번(순간이동·방화) 입력도 탈 라샤 HUD 및 진단 로그에 반영
                        self.engine.record_manual_key("1")
                if (
                    msg in (0x0101, 0x0105)
                    and data.vkCode == 0x31
                    and not (data.flags & 0x10)
                ):
                    self.engine.manual_key_up()
                # 물리 '1' 키(vkCode 0x31)만 가로채고, 매크로가 보낸 가상 입력(LLKHF_INJECTED=0x10)은 통과
                if (
                    msg in (0x0100, 0x0104)  # WM_KEYDOWN, WM_SYSKEYDOWN
                    and data.vkCode == 0x31
                    and not (data.flags & 0x10)
                    and self.config.get("use_manual_telpo")
                    and self.engine.is_running()
                ):
                    self.engine.manual_key_down()
                    self.listener.suppress_event()
                elif (
                    msg in (0x0101, 0x0105)  # WM_KEYUP, WM_SYSKEYUP
                    and data.vkCode == 0x31
                    and not (data.flags & 0x10)
                    and self.config.get("use_manual_telpo")
                    and self.engine.is_running()
                ):
                    self.listener.suppress_event()
            except Exception:
                pass
            return True

        def _start_kb_listener() -> None:
            self.listener = keyboard.Listener(
                on_press=on_press,
                win32_event_filter=win32_event_filter,
            )
            self.listener.daemon = True
            self.listener.start()

        _start_kb_listener()

        def _watch_listener() -> None:
            if self._closing:
                return
            try:
                if not hasattr(self, "listener") or not self.listener.running:
                    _start_kb_listener()
            except Exception:
                pass
            self.root.after(2000, _watch_listener)

        self.root.after(2000, _watch_listener)

        def on_click(_x, _y, button, pressed):
            if self._closing:
                return False
            if pressed and button == mouse.Button.middle:
                now = time.monotonic()
                if now - self._last_middle_time < HOTKEY_DEBOUNCE:
                    return
                self._last_middle_time = now
                self.root.after(0, self.on_toggle)

        self.mouse_listener = mouse.Listener(on_click=on_click)
        self.mouse_listener.daemon = True
        self.mouse_listener.start()

    def _update_status_ui(self, running: bool) -> None:
        self._last_ui_running = running
        if hasattr(self, "overlay"):
            self.overlay.set_running(running, self.engine.get_element_remaining())
        if running:
            self.status_frame.configure(
                bg=self.BG_GREEN, highlightbackground=self.ACCENT_GREEN
            )
            self.status_label.configure(
                text="● 전자동 실행 중 (3중첩 유지중)",
                fg=self.ACCENT_GREEN,
                bg=self.BG_GREEN,
            )
        else:
            self.status_frame.configure(
                bg=self.BG_RED, highlightbackground=self.ACCENT_RED
            )
            self.status_label.configure(
                text="■ 정지됨", fg=self.ACCENT_RED, bg=self.BG_RED
            )

    def on_start(self) -> None:
        if self._closing:
            return
        self._normalize_entries()
        self.engine.start_macro()
        self._update_status_ui(True)
        if self.config.get("use_sound", True):
            play_status_beep(True)

    def on_stop(self) -> None:
        if self._closing:
            return
        self.engine.stop_macro()
        self._update_status_ui(False)
        if self.config.get("use_sound", True):
            play_status_beep(False)

    def on_toggle(self) -> None:
        if self._closing:
            return
        if self.engine.is_running():
            self.on_stop()
        else:
            self.on_start()

    def on_loot_toggle(self) -> None:
        if self._closing:
            return
        if self.looter.is_running():
            self.looter.stop()
            self.btn_loot.configure(text="자동 줍기 (W)", bg="#2563eb")
            return
        if self.engine.is_running():
            self.on_stop()
        self.btn_loot.configure(text="줍기 중지 (W)", bg="#d97706")

        def _done():
            if not self._closing:
                self.root.after(
                    0,
                    lambda: self.btn_loot.configure(
                        text="자동 줍기 (W)", bg="#2563eb"
                    ),
                )
                if self.config.get("use_sound", True):
                    play_status_beep(False)

        self.looter.start(on_done_cb=_done)

    def on_exit(self) -> None:
        if self._closing:
            return
        self._closing = True
        self.looter.stop()
        self.engine.shutdown()
        try:
            if hasattr(self, "listener") and self.listener.running:
                self.listener.stop()
        except Exception:
            pass
        try:
            if hasattr(self, "mouse_listener") and self.mouse_listener.running:
                self.mouse_listener.stop()
        except Exception:
            pass
        save_config(self.config_path, self.config)
        self.optimizer.restore()
        if hasattr(self, "overlay"):
            self.overlay.destroy()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    MacroGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
