# 디아블로 4 원소술사 탈 라샤·명멸걸음 완전 전자동 매크로 GUI 애플리케이션

import ctypes
import json
import os
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk
import winsound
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
    "use_force_move": True,
    "use_blizzard": True,
    "use_teleport": True,
    "use_evade": True,
    "use_ice_armor": True,
    "use_unstable": True,
    "use_hydra": True,
    "use_sound": True,
    "interval_blizzard": 0.30,
    "interval_ball": 0.25,
    "interval_evade": 1.6,
    "interval_telpo": 0.55,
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
                cfg[key] = bool(raw[key])
            else:
                try:
                    val = float(raw[key])
                    if val >= MIN_INTERVAL:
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


class MacroEngine:
    """세션 토큰(session_id) 기반 스레드 격리와 탈 라샤 3중첩 유지 로직을 담당하는 매크로 엔진."""

    def __init__(self, initial_config: dict):
        self.kb = keyboard.Controller()
        self.ms = mouse.Controller()

        self.input_lock = threading.Lock()
        self.state_lock = threading.Lock()

        self._config = dict(initial_config)
        self.running = False
        self.session_id = 0
        self._alive = True

        self.last_valid_stack_time = 0.0
        self.last_tal_rasha_time = 0.0
        self._last_manual_trigger = 0.0
        self._last_manual_teleport = 0.0
        self._manual_move_at = 0.0
        self._manual_bliz_pending = False
        self._manual_key_held = False
        self._in_tal_rasha_cycle = False
        self._force_move_held = False

        self._worker = None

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
            self.session_id += 1
            self.running = True
            self._last_manual_teleport = 0.0
            self._manual_move_at = 0.0
            self._manual_bliz_pending = False
            self._manual_key_held = False
            self._in_tal_rasha_cycle = False
            my_session = self.session_id

        worker = threading.Thread(
            target=self._combat_loop, args=(my_session,), daemon=True
        )
        with self.state_lock:
            self._worker = worker
        worker.start()
        return my_session

    def stop_macro(self) -> int:
        """즉시 running을 해제하고 session_id를 증가시켜 이전 워커의 잔여 입력을 차단한다."""
        with self.state_lock:
            self.running = False
            self.session_id += 1
            return self.session_id

    def shutdown(self) -> None:
        with self.state_lock:
            self._alive = False
            self.running = False
            self.session_id += 1
            worker = self._worker
        if worker is not None and worker.is_alive():
            worker.join(timeout=0.5)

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

    def press_key(self, key, my_session: int) -> bool:
        """try...finally로 안전한 키 릴리즈를 보장하며 단일 키를 입력한다."""
        if not self.is_session_active(my_session):
            return False
        with self.input_lock:
            if not self.is_session_active(my_session):
                return False
            pressed = False
            try:
                self.kb.press(key)
                pressed = True
                time.sleep(KEY_TAP_HOLD)
            finally:
                if pressed:
                    self.kb.release(key)
        return True

    def click_mouse(self, button: mouse.Button, my_session: int) -> bool:
        """try...finally로 안전한 버튼 릴리즈를 보장하며 마우스를 클릭한다."""
        if not self.is_session_active(my_session):
            return False
        with self.input_lock:
            if not self.is_session_active(my_session):
                return False
            pressed = False
            try:
                self.ms.press(button)
                pressed = True
                time.sleep(KEY_TAP_HOLD)
            finally:
                if pressed:
                    self.ms.release(button)
        return True

    def shift_click_mouse(self, button: mouse.Button, my_session: int) -> bool:
        """Shift를 누른 채 클릭해 이동 중에도 제자리 즉시 시전을 보장한다."""
        if not self.is_session_active(my_session):
            return False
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
            finally:
                if btn_pressed:
                    self.ms.release(button)
                if shift_pressed:
                    self.kb.release(keyboard.Key.shift)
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
        """구상 번개 전용 루프: Shift 정지 없이 1틱당 1스킬씩 분산 시전해 버벅임 없이 부드럽게 동작한다."""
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
            acted = False

            if cfg["use_teleport"] and (now - last_teleport >= 6.9):
                if not self.press_key("1", my_session):
                    return
                last_teleport = time.monotonic()
                acted = True
            elif cfg["use_tal_rasha"] and (now - last_flame >= 10.5):
                if not self.press_key("3", my_session):
                    return
                last_flame = time.monotonic()
                acted = True
            elif cfg["use_tal_rasha"] and cfg["use_ice_armor"] and (now - last_ice >= 10.5):
                if not self.press_key("2", my_session):
                    return
                last_ice = time.monotonic()
                acted = True
            elif cfg["use_tal_rasha"] and cfg["use_hydra"] and (now - last_hydra >= 9.5):
                if not self.press_key("4", my_session):
                    return
                last_hydra = time.monotonic()
                acted = True
            elif cfg["use_tal_rasha"] and cfg["use_unstable"] and (now - last_unstable >= 7.0):
                if not self.click_mouse(mouse.Button.right, my_session):
                    return
                last_unstable = time.monotonic()
                acted = True
            elif cfg["use_evade"] and (now - last_evade >= cfg["interval_evade"]):
                if not self.press_key(keyboard.Key.space, my_session):
                    return
                last_evade = time.monotonic()
                acted = True
            elif cfg["use_blizzard"] and (now - last_ball >= cfg["interval_blizzard"]):
                if not self.click_mouse(mouse.Button.left, my_session):
                    return
                last_ball = time.monotonic()
                acted = True

            if not self.smart_sleep(0.05 if acted else 0.02, my_session):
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

            if cfg["use_teleport"] and (now - last_teleport >= 6.75):
                if not self.press_key("1", my_session):
                    return
                last_teleport = time.monotonic()
            if cfg.get("use_ball_flame", True) and (now - last_flame >= 10.8):
                if not self.press_key("3", my_session):
                    return
                last_flame = time.monotonic()
            if cfg["use_ice_armor"] and (now - last_ice >= 10.8):
                if not self.press_key("2", my_session):
                    return
                last_ice = time.monotonic()
            if cfg["use_hydra"] and (now - last_hydra >= 7.0):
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

    def _combat_loop(self, my_session: int) -> None:
        try:
            cfg = self.get_config_snapshot()
            if cfg.get("use_walk_mode"):
                self._walk_loop(my_session)
                return
            if cfg.get("use_ball_lightning"):
                self._ball_lightning_loop(my_session)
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
        except Exception:
            with self.state_lock:
                if self.session_id == my_session:
                    self.running = False
        finally:
            self.release_force_move()


class StatusOverlay:
    """게임 화면 상단 중앙에 매크로 동작 상태(초록/빨강 원)를 클릭 투과로 표시하는 오버레이."""

    TRANSPARENT_KEY = "#010203"
    SIZE = 24

    def __init__(self, master: tk.Tk):
        self.win = tk.Toplevel(master)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=self.TRANSPARENT_KEY)
        if os.name == "nt":
            self.win.attributes("-transparentcolor", self.TRANSPARENT_KEY)

        screen_w = self.win.winfo_screenwidth()
        x = (screen_w - self.SIZE) // 2
        y = 10
        self.win.geometry(f"{self.SIZE}x{self.SIZE}+{x}+{y}")

        self.canvas = tk.Canvas(
            self.win,
            width=self.SIZE,
            height=self.SIZE,
            bg=self.TRANSPARENT_KEY,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack()
        self.dot = self.canvas.create_oval(
            3, 3, self.SIZE - 3, self.SIZE - 3, fill="#ef4444", outline="#7f1d1d", width=2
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

    def set_running(self, running: bool) -> None:
        if running:
            self.canvas.itemconfigure(self.dot, fill="#10b981", outline="#064e3b")
        else:
            self.canvas.itemconfigure(self.dot, fill="#ef4444", outline="#7f1d1d")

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
        self._closing = False
        self._last_f11_time = 0.0
        self._last_f12_time = 0.0
        self._last_middle_time = 0.0
        self._last_tilde_time = 0.0

        self._setup_window()
        self._build_variables()
        self._build_ui()
        self.overlay = StatusOverlay(self.root)
        self._bind_hotkeys()
        self._update_status_ui(False)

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
        self.var_use_force_move = tk.BooleanVar(value=self.config["use_force_move"])
        self.var_use_blizzard = tk.BooleanVar(value=self.config["use_blizzard"])
        self.var_use_teleport = tk.BooleanVar(value=self.config["use_teleport"])
        self.var_use_evade = tk.BooleanVar(value=self.config["use_evade"])
        self.var_use_ice_armor = tk.BooleanVar(value=self.config["use_ice_armor"])
        self.var_use_unstable = tk.BooleanVar(value=self.config["use_unstable"])
        self.var_use_hydra = tk.BooleanVar(value=self.config["use_hydra"])
        self.var_use_sound = tk.BooleanVar(value=self.config["use_sound"])

        self.var_int_blizzard = tk.StringVar(value=f"{self.config['interval_blizzard']}")
        self.var_int_ball = tk.StringVar(value=f"{self.config['interval_ball']}")
        self.var_int_evade = tk.StringVar(value=f"{self.config['interval_evade']}")
        self.var_int_telpo = tk.StringVar(value=f"{self.config['interval_telpo']}")

        self.var_validation_msg = tk.StringVar(value="")

        for var in (
            self.var_use_tal_rasha,
            self.var_use_telpo_rush,
            self.var_use_manual_telpo,
            self.var_use_walk_mode,
            self.var_use_ball_lightning,
            self.var_use_ball_flame,
            self.var_use_force_move,
            self.var_use_blizzard,
            self.var_use_teleport,
            self.var_use_evade,
            self.var_use_ice_armor,
            self.var_use_unstable,
            self.var_use_hydra,
            self.var_use_sound,
        ):
            var.trace_add("write", self._on_option_changed)

        for var in (
            self.var_int_blizzard,
            self.var_int_ball,
            self.var_int_evade,
            self.var_int_telpo,
        ):
            var.trace_add("write", self._on_interval_changed)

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
        self.notebook.add(card, text="정전기 눈보라")
        self.notebook.add(ball_card, text="구상 번개")
        if self.config.get("use_ball_lightning"):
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
        self._add_fixed_row(
            ball_card,
            "1번 키: 순간이동 (해제 시 수동)",
            self.var_use_teleport,
            "수동 기본값",
        )
        self._add_fixed_row(
            ball_card,
            "2번 키: 얼음 갑옷 (서리 · 10.5초)",
            self.var_use_ice_armor,
            "10.5초 간격",
        )
        self._add_fixed_row(
            ball_card,
            "3번 키: 화염 보호막 (감전 · 10.5초)",
            self.var_use_ball_flame,
            "10.5초 간격",
        )
        self._add_editable_row(
            ball_card,
            "4번 키: 구상 번개 (주력 · 0.25초=초당4회)",
            self.var_use_blizzard,
            self.var_int_ball,
        )
        self._add_fixed_row(
            ball_card,
            "좌클릭: 히드라 (서리 · 7.0초)",
            self.var_use_hydra,
            "9.5초 간격",
        )
        self._add_fixed_row(
            ball_card,
            "우클릭: 불안정한 전류 (감전 · 7.0초)",
            self.var_use_unstable,
            "7.0초 간격",
        )
        self._add_editable_row(
            ball_card,
            "Space: 피하기 (해제 시 수동)",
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
        tk.Label(
            footer,
            text="※ ` 키 / 휠 클릭: 시작·중지 토글 · F11/F12/F8 지원 · config.json 자동 저장",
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

    def _on_tab_changed(self, _event=None) -> None:
        if not hasattr(self, "notebook"):
            return
        idx = self.notebook.index(self.notebook.select())
        if idx == 1 and not self.var_use_ball_lightning.get():
            self.var_use_ball_lightning.set(True)
        elif idx == 0 and self.var_use_ball_lightning.get():
            self.var_use_ball_lightning.set(False)

    def _on_option_changed(self, *_args) -> None:
        if getattr(self, "_syncing_mode", False):
            return
        prev_rush = bool(self.config.get("use_telpo_rush", False))
        prev_manual = bool(self.config.get("use_manual_telpo", False))
        prev_walk = bool(self.config.get("use_walk_mode", False))
        prev_ball = bool(self.config.get("use_ball_lightning", False))
        new_rush = self.var_use_telpo_rush.get()
        new_manual = self.var_use_manual_telpo.get()
        new_walk = self.var_use_walk_mode.get()
        new_ball = self.var_use_ball_lightning.get()

        if (
            new_rush != prev_rush
            or new_manual != prev_manual
            or new_walk != prev_walk
            or new_ball != prev_ball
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
                    self.var_use_evade.set(False)
                elif not new_rush and not new_manual and not new_walk and not new_ball:
                    self.var_use_teleport.set(True)
                    self.var_use_evade.set(True)
            finally:
                self._syncing_mode = False

        self.config["use_tal_rasha"] = self.var_use_tal_rasha.get()
        self.config["use_telpo_rush"] = new_rush
        self.config["use_manual_telpo"] = new_manual
        self.config["use_walk_mode"] = new_walk
        self.config["use_ball_lightning"] = new_ball
        self.config["use_ball_flame"] = self.var_use_ball_flame.get()
        self.config["use_force_move"] = self.var_use_force_move.get()
        self.config["use_blizzard"] = self.var_use_blizzard.get()
        self.config["use_teleport"] = self.var_use_teleport.get()
        self.config["use_evade"] = self.var_use_evade.get()
        self.config["use_ice_armor"] = self.var_use_ice_armor.get()
        self.config["use_unstable"] = self.var_use_unstable.get()
        self.config["use_hydra"] = self.var_use_hydra.get()
        self.config["use_sound"] = self.var_use_sound.get()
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
        ok_bliz = self._parse_interval(self.var_int_blizzard.get(), "interval_blizzard")
        ok_ball = self._parse_interval(self.var_int_ball.get(), "interval_ball")
        ok_evade = self._parse_interval(self.var_int_evade.get(), "interval_evade")
        ok_telpo = self._parse_interval(self.var_int_telpo.get(), "interval_telpo")

        if ok_bliz and ok_ball and ok_evade and ok_telpo:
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
        if not self._parse_interval(self.var_int_blizzard.get(), "interval_blizzard"):
            self.var_int_blizzard.set(f"{self.config['interval_blizzard']}")
        if not self._parse_interval(self.var_int_ball.get(), "interval_ball"):
            self.var_int_ball.set(f"{self.config['interval_ball']}")
        if not self._parse_interval(self.var_int_evade.get(), "interval_evade"):
            self.var_int_evade.set(f"{self.config['interval_evade']}")
        if not self._parse_interval(self.var_int_telpo.get(), "interval_telpo"):
            self.var_int_telpo.set(f"{self.config['interval_telpo']}")
        self.var_validation_msg.set("")

    def _bind_hotkeys(self) -> None:
        def on_press(key):
            if self._closing:
                return False
            now = time.monotonic()
            if key == keyboard.Key.f11:
                if now - self._last_f11_time < HOTKEY_DEBOUNCE:
                    return
                self._last_f11_time = now
                self.root.after(0, self.on_start)
            elif key == keyboard.Key.f12:
                if now - self._last_f12_time < HOTKEY_DEBOUNCE:
                    return
                self._last_f12_time = now
                self.root.after(0, self.on_stop)
            elif key == keyboard.Key.f8:
                self.root.after(0, self.on_exit)
            elif getattr(key, "vk", None) == 192 or getattr(key, "char", None) in ("`", "~"):
                if now - self._last_tilde_time < HOTKEY_DEBOUNCE:
                    return
                self._last_tilde_time = now
                self.root.after(0, self.on_toggle)

        def win32_event_filter(msg, data):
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
            return True

        self.listener = keyboard.Listener(
            on_press=on_press,
            win32_event_filter=win32_event_filter,
        )
        self.listener.daemon = True
        self.listener.start()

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
        if hasattr(self, "overlay"):
            self.overlay.set_running(running)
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

    def on_exit(self) -> None:
        if self._closing:
            return
        self._closing = True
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
        if hasattr(self, "overlay"):
            self.overlay.destroy()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    MacroGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
