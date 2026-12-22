# 디아블로 4 매크로 안전장치 및 진단 로그 재현 가능 단위 테스트 (실제 OS 입력 없음)

import glob
import json
import os
import shutil
import tempfile
import time
import unittest

import main


class DummyController:
    def __init__(self):
        self.events = []

    def press(self, key):
        self.events.append(("press", str(key)))

    def release(self, key):
        self.events.append(("release", str(key)))


class MacroSafetyAndLogTests(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp(prefix="d4_macro_test_")

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_stop_and_shutdown_release_force_move_key(self):
        cfg = dict(main.DEFAULT_CONFIG)
        cfg["use_diag_log"] = False
        engine = main.MacroEngine(cfg, log_base_dir=self.tmp_dir)
        dummy_kb = DummyController()
        engine.kb = dummy_kb
        engine._is_game_foreground = lambda: True

        engine._sync_force_move(True)
        self.assertTrue(engine._force_move_held)
        self.assertIn(("press", "="), dummy_kb.events)

        # session_id가 증가하는 stop_macro()에서도 직접 '=' 해제가 호출되어야 함
        engine.stop_macro("USER_STOP")
        self.assertFalse(engine._force_move_held)
        self.assertIn(("release", "="), dummy_kb.events)

        # shutdown()에서도 동일하게 해제 보장
        dummy_kb.events.clear()
        engine._sync_force_move(True)
        engine.shutdown()
        self.assertFalse(engine._force_move_held)
        self.assertIn(("release", "="), dummy_kb.events)

    def test_foreground_exception_blocks_input(self):
        engine = main.MacroEngine(dict(main.DEFAULT_CONFIG), log_base_dir=self.tmp_dir)
        orig_ctypes = main.ctypes

        class BrokenCtypes:
            @property
            def windll(self):
                raise RuntimeError("mock windll failure")

        main.ctypes = BrokenCtypes()
        try:
            self.assertFalse(engine._is_game_foreground())
        finally:
            main.ctypes = orig_ctypes
            engine.shutdown()

    def test_load_config_sanitizes_invalid_numbers_and_bool_strings(self):
        cfg_path = os.path.join(self.tmp_dir, "config.json")
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "interval_ball": float("nan"),
                    "interval_evade": float("inf"),
                    "interval_telpo": True,
                    "use_sound": "false",
                    "use_diag_log": "true",
                },
                f,
            )
        cfg = main.load_config(cfg_path)
        self.assertEqual(cfg["interval_ball"], main.DEFAULT_CONFIG["interval_ball"])
        self.assertEqual(cfg["interval_evade"], main.DEFAULT_CONFIG["interval_evade"])
        self.assertEqual(cfg["interval_telpo"], main.DEFAULT_CONFIG["interval_telpo"])
        self.assertFalse(cfg["use_sound"])
        self.assertTrue(cfg["use_diag_log"])

    def test_diagnostic_logger_schema_and_truncation(self):
        cfg = dict(main.DEFAULT_CONFIG)
        cfg["use_ball_lightning"] = True
        cfg["use_diag_log"] = True

        lg = main.DiagnosticLogger(base_dir=self.tmp_dir)
        lg.MAX_FILE_BYTES = 600  # 절단 테스트용 작은 한도

        lg.start_session(1, cfg)
        for _ in range(5):
            lg.log_event(1, "INPUT_SENT", "구상 번개", "감전", 250, "SENT")
            time.sleep(0.005)
        lg.log_event(1, "INPUT_BLOCKED", "순간이동", "방화", 6750, "BLOCKED", "FOCUS_LOST")
        lg.stop_session(1, "USER_STOP")

        events_files = glob.glob(os.path.join(self.tmp_dir, "logs", "*_s1_events.jsonl"))
        obs_files = glob.glob(os.path.join(self.tmp_dir, "logs", "*_s1_observations.csv"))
        sum_files = glob.glob(os.path.join(self.tmp_dir, "logs", "*_s1_summary.md"))
        self.assertEqual(len(events_files), 1)
        self.assertEqual(len(obs_files), 1)
        self.assertEqual(len(sum_files), 1)

        with open(events_files[0], encoding="utf-8") as f:
            records = [json.loads(line) for line in f]
        self.assertEqual(records[0]["event_type"], "SESSION_START")
        self.assertEqual(records[-1]["event_type"], "SESSION_STOP")
        self.assertIn("force_move=", records[0]["evidence_ref"])

        with open(sum_files[0], encoding="utf-8") as f:
            summary_txt = f.read()
        self.assertIn("UNKNOWN", summary_txt)
        self.assertIn("로그 절단 여부: `YES", summary_txt)
        self.assertIn("OS 입력 전송 완료 시각 기준", summary_txt)

    def test_enchant_preset_auto_toggles_evade(self):
        from unittest import mock
        import tkinter as tk
        root = tk.Tk()
        root.withdraw()
        try:
            app = main.MacroGUI.__new__(main.MacroGUI)
            app.root = root
            app._closing = False
            app.config_path = os.path.join(self.tmp_dir, "config.json")
            app.config = dict(main.DEFAULT_CONFIG)
            app.engine = mock.MagicMock()
            app.engine.is_running.return_value = False
            app.engine.logger = mock.MagicMock()
            app.engine.logger.last_error = ""
            app._build_variables()

            app.var_use_enchant_ball_teleport.set(True)
            self.assertFalse(app.var_use_enchant_ball_hydra.get())
            self.assertFalse(app.var_use_evade.get())

            app.var_use_enchant_ball_hydra.set(True)
            self.assertFalse(app.var_use_enchant_ball_teleport.get())
            self.assertTrue(app.var_use_evade.get())
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
