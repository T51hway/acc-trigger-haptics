"""Isolated lifecycle tests for the Qt panel (real Runtime, fake hardware/proxy)."""

import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtGui import QPalette  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import panel  # noqa: E402
import qt_panel  # noqa: E402
import runtime  # noqa: E402
from i18n import set_language, t  # noqa: E402
from qt_panel_fakes import (  # noqa: E402
    FakeEngine, FakePadDriver, FakeRunner, FakeTelemetry, wait_until,
)

APP = QApplication.instance() or QApplication([])
assert APP.setStyle("windows11") is not None
set_language("zh")
ROLE = QPalette.ColorRole


class OffscreenPanelCase(unittest.TestCase):
    def setUp(self):
        FakeRunner.instances = []
        self.temp = tempfile.TemporaryDirectory()
        self.tmp = Path(self.temp.name)
        self.patches = [
            mock.patch.object(panel, "LOG_PATH", self.tmp / "panel.log"),
            mock.patch.object(panel, "SETTINGS_PATH",
                              self.tmp / "panel-settings.json"),
            mock.patch.object(panel, "config_path",
                              side_effect=lambda: self.tmp / "tuning.toml"),
            mock.patch.object(qt_panel, "system_language", return_value="zh"),
            mock.patch.object(panel, "proxy_state",
                              return_value=("none", None)),
        ]
        for patch in self.patches:
            patch.start()
        self.panels = []

    def tearDown(self):
        for window in self.panels:
            try:
                window.timer.stop()
                window.runner.alive = False
                window.runner.writer = False
                if getattr(window, "_proxy_thread", None) is not None:
                    window._proxy_thread.join(3.0)
                window.close()
                if window._log_handler is not None:
                    window._close_logging()
                window.deleteLater()
            except Exception:
                pass
        APP.processEvents()
        for patch in reversed(self.patches):
            patch.stop()
        self.temp.cleanup()
        set_language("zh")

    def track(self, window):
        self.panels.append(window)
        return window


class PanelUnitTests(OffscreenPanelCase):
    def setUp(self):
        super().setUp()
        self.now = 1000.0
        self.mono = mock.patch.object(
            qt_panel, "monotonic", new=lambda: self.now)
        self.mono.start()
        self.proxy = ("none", None)
        self.proxy_patch = mock.patch.object(
            qt_panel.panel, "proxy_state",
            side_effect=lambda folder=None: self.proxy)
        self.proxy_patch.start()
        self.runner_patch = mock.patch.object(qt_panel, "QtRunner", FakeRunner)
        self.runner_patch.start()

    def tearDown(self):
        self.proxy_patch.stop()
        self.runner_patch.stop()
        self.mono.stop()
        super().tearDown()

    def make_panel(self, show=False):
        set_language("zh")
        window = self.track(qt_panel.Panel())
        if show:
            window.show()
            APP.processEvents()
        return window

    def set_state(self, window, *, acc=False, pad=False, driving=False):
        window.runner.state_dict.update(acc=acc, pad=pad, driving=driving)

    def indicator(self, window, key):
        name, symbol, value = window.indicators[key]
        return (name.text(), symbol.text(), value.text(),
                symbol.foregroundRole(), value.accessibleName())

    def test_indicator_mapping_and_colors_zh_and_en(self):
        window = self.make_panel()
        self.assertEqual(
            self.indicator(window, "proxy"),
            ("代理 DLL", "○", "未安装", ROLE.WindowText, "代理 DLL:未安装"))
        self.assertEqual(
            self.indicator(window, "pad"),
            ("手柄", "○", "等待连接", ROLE.WindowText, "手柄:等待连接"))
        self.assertEqual(
            self.indicator(window, "acc"),
            ("ACC 遥测", "○", "等待游戏", ROLE.WindowText,
             "ACC 遥测:等待游戏"))
        self.assertEqual(
            self.indicator(window, "drive"),
            ("震动", "○", "待命", ROLE.WindowText, "震动:待命"))
        self.assertEqual(window.status_label.text(), t("status_wait_pad"))
        self.assertTrue(window.enable_check.isChecked())

        self.proxy = ("ours", "xinput1_3.dll")
        self.set_state(window, acc=True, pad=True, driving=True)
        window._invalidate_proxy_cache()
        window._tick()
        self.assertEqual(
            self.indicator(window, "proxy"),
            ("代理 DLL", "●", "已安装", ROLE.Accent, "代理 DLL:已安装"))
        self.assertEqual(
            self.indicator(window, "pad"),
            ("手柄", "●", "已连接", ROLE.Accent, "手柄:已连接"))
        self.assertEqual(
            self.indicator(window, "acc"),
            ("ACC 遥测", "●", "更新中", ROLE.Accent, "ACC 遥测:更新中"))
        self.assertEqual(
            self.indicator(window, "drive"),
            ("震动", "●", "运行中", ROLE.Accent, "震动:运行中"))
        self.assertEqual(window.status_label.text(),
                         t("status_haptics_running"))

        # driving=True alone must not be reported as normal running.
        self.proxy = ("unknown", "xinput1_3.dll")
        self.set_state(window, acc=False, pad=False, driving=True)
        window._invalidate_proxy_cache()
        window._tick()
        self.assertEqual(
            self.indicator(window, "proxy"),
            ("代理 DLL", "?", "无法确认归属", ROLE.WindowText,
             "代理 DLL:无法确认归属"))
        self.assertEqual(
            self.indicator(window, "pad"),
            ("手柄", "○", "等待连接", ROLE.WindowText, "手柄:等待连接"))
        self.assertEqual(
            self.indicator(window, "acc"),
            ("ACC 遥测", "○", "等待游戏", ROLE.WindowText,
             "ACC 遥测:等待游戏"))
        self.assertEqual(
            self.indicator(window, "drive"),
            ("震动", "○", "待命", ROLE.WindowText, "震动:待命"))

        # Disabling the switch is off even if the runtime snapshot still has
        # driving=True for a moment; pad/telemetry remain visible.
        self.set_state(window, acc=True, pad=True, driving=True)
        window.enable_check.setChecked(False)
        APP.processEvents()
        self.proxy = ("ours", "xinput1_3.dll")
        window._invalidate_proxy_cache()
        window._tick()
        self.assertEqual(
            self.indicator(window, "pad")[2], "已连接")
        self.assertEqual(
            self.indicator(window, "acc")[2], "更新中")
        self.assertEqual(
            self.indicator(window, "drive"),
            ("震动", "○", "已关闭", ROLE.WindowText, "震动:已关闭"))
        self.assertEqual(window.status_label.text(),
                         t("status_haptics_off"))
        self.assertFalse(window.enable_check.isChecked())

        # Pad reconnect / telemetry recovery while off must not re-enable.
        self.set_state(window, acc=False, pad=False, driving=False)
        window._tick()
        self.set_state(window, acc=True, pad=True, driving=True)
        window._tick()
        self.assertFalse(window.enable_check.isChecked())
        self.assertEqual(window.indicators["drive"][2].text(), "已关闭")

        window.enable_check.setChecked(True)
        APP.processEvents()
        window._tick()
        self.assertEqual(window.indicators["drive"][2].text(), "运行中")

        set_language("en")
        window._invalidate_proxy_cache()
        window._tick()
        self.assertEqual(
            self.indicator(window, "proxy"),
            ("Proxy DLL", "●", "installed", ROLE.Accent,
             "Proxy DLL: installed"))
        self.assertEqual(
            self.indicator(window, "pad"),
            ("Controller", "●", "connected", ROLE.Accent,
             "Controller: connected"))
        self.assertEqual(
            self.indicator(window, "acc"),
            ("ACC telemetry", "●", "live", ROLE.Accent,
             "ACC telemetry: live"))
        self.assertEqual(
            self.indicator(window, "drive"),
            ("Haptics", "●", "running", ROLE.Accent, "Haptics: running"))

        # Telemetry gap has a reliable message only after a stale diagnostic.
        self.set_state(window, acc=False, pad=True, driving=True)
        window._log(t("log_prefix_telemetry", "12:00:00",
                      t("tel_stale_short", 0.5)))
        window._tick()
        self.assertEqual(
            self.indicator(window, "acc"),
            ("ACC telemetry", "○", "interrupted", ROLE.WindowText,
             "ACC telemetry: interrupted"))
        window._log(t("log_prefix_telemetry", "12:00:01",
                      t("tel_recovered")))
        self.set_state(window, acc=True, pad=True, driving=True)
        window._tick()
        self.assertEqual(self.indicator(window, "acc")[2], "live")

    def test_enable_switch_defaults_on_and_rapid_toggle_reuses_session(self):
        window = self.make_panel()
        self.assertEqual(len(FakeRunner.instances), 1)
        self.assertEqual(window.runner.drive_requests, [True])
        self.assertTrue(window.timer.isActive())
        self.assertEqual(window.timer.interval(), 200)
        self.assertTrue(window.enable_check.isEnabled())
        self.assertTrue(window.enable_check.isChecked())
        self.assertTrue(window.install_button.isEnabled())
        self.assertTrue(window.restore_button.isEnabled())

        for state in (False, True, False, True):
            window.enable_check.setChecked(state)
            APP.processEvents()
        self.assertEqual(len(FakeRunner.instances), 1)
        self.assertEqual(
            window.runner.drive_requests, [True, False, True, False, True])
        self.assertTrue(window.enable_check.isChecked())

        self.set_state(window, acc=True, pad=True, driving=True)
        window._tick()
        self.assertEqual(window.indicators["drive"][2].text(), "运行中")
        window.enable_check.setChecked(False)
        APP.processEvents()
        self.assertEqual(window.runner.drive_requests[-1], False)
        window._tick()
        self.assertEqual(window.indicators["drive"][2].text(), "已关闭")
        self.assertFalse(window.enable_check.isChecked())

        window.enable_check.setChecked(True)
        APP.processEvents()
        self.assertEqual(window.runner.drive_requests[-1], True)
        window._tick()
        self.assertEqual(window.indicators["drive"][2].text(), "运行中")
        self.assertEqual(len(FakeRunner.instances), 1)

    def test_language_switch_translates_switch_status_and_transient_expires(self):
        window = self.make_panel()
        self.set_state(window, acc=True, pad=True, driving=True)
        window._tick()
        window.enable_check.setChecked(False)
        APP.processEvents()
        window._tick()
        self.assertEqual(window.status_label.text(), "震动已关闭")
        window.lang_box.setCurrentIndex(window.lang_box.findData("en"))
        APP.processEvents()
        self.assertEqual(window.enable_check.text(), "Enable haptics")
        self.assertEqual(window.indicators["drive"][0].text(), "Haptics")
        self.assertEqual(window.indicators["drive"][2].text(), "off")
        self.assertEqual(window.status_label.text(),
                         t("log_language", "English"))
        self.now += 3.0
        window._tick()
        self.assertEqual(window.status_label.text(), "Haptics off")
        window.enable_check.setChecked(True)
        APP.processEvents()
        window._tick()
        self.assertEqual(window.indicators["drive"][2].text(), "running")
        self.assertEqual(window.status_label.text(), "Haptics running")
        window.lang_box.setCurrentIndex(window.lang_box.findData("zh"))
        APP.processEvents()
        self.now += 3.0
        window._tick()
        self.assertEqual(window.enable_check.text(), "启用震动")
        self.assertEqual(window.status_label.text(), "震动运行中")

    def test_dead_runner_with_live_writer_blocks_parallel_runtime(self):
        window = self.make_panel()
        first = window.runner
        first.alive = False
        first.writer = True
        window._tick()
        self.assertFalse(window.enable_check.isEnabled())
        self.assertFalse(window.install_button.isEnabled())
        self.assertFalse(window.restore_button.isEnabled())
        self.assertEqual(window.indicators["drive"][2].text(), "异常")
        window._set_enabled(True)
        self.assertEqual(len(FakeRunner.instances), 1)
        self.assertIs(window.runner, first)

        first.writer = False
        window._tick()
        self.assertTrue(window.enable_check.isEnabled())
        self.assertTrue(window.install_button.isEnabled())
        window.enable_check.setChecked(False)
        APP.processEvents()
        window.enable_check.setChecked(True)
        APP.processEvents()
        self.assertEqual(len(FakeRunner.instances), 2)
        second = window.runner
        self.assertIsNot(second, first)
        self.assertTrue(second.started)
        self.assertEqual(second.drive_requests, [True])

    def test_idle_close_requests_stop_and_accepts_when_threads_end(self):
        window = self.make_panel()
        self.assertFalse(window.close())
        runner = window.runner
        self.assertEqual(runner.stop_requests, 1)
        self.assertEqual(runner.drive_requests, [True, False])
        self.assertEqual(window.close_deadline, 1003.0)
        self.assertFalse(window.enable_check.isEnabled())
        self.assertFalse(window.install_button.isEnabled())
        self.assertFalse(window.restore_button.isEnabled())
        self.assertTrue(window.timer.isActive())

        runner.alive = False
        runner.writer = False
        window._tick()
        self.assertFalse(window.timer.isActive())
        self.assertFalse(window.isVisible())

    def test_repeated_close_shares_deadline_and_does_not_create_runtime(self):
        window = self.make_panel(show=True)
        self.assertTrue(window.isVisible())
        self.assertFalse(window.close())
        runner = window.runner
        deadline = window.close_deadline
        self.assertEqual(deadline, 1003.0)
        self.assertFalse(window.close())
        self.assertEqual(window.close_deadline, deadline)
        self.assertEqual(runner.stop_requests, 1)
        self.assertEqual(len(FakeRunner.instances), 1)
        runner.alive = False
        runner.writer = False
        window._tick()
        self.assertFalse(window.timer.isActive())
        self.assertFalse(window.isVisible())

    def test_close_timeout_shows_error_keeps_window_and_retries(self):
        window = self.make_panel(show=True)
        self.assertTrue(window.isVisible())
        self.assertFalse(window.close())
        runner = window.runner
        self.assertEqual(runner.stop_requests, 1)
        self.now = 1001.0
        window._tick()
        self.assertTrue(window.close_error.isHidden())
        self.assertIsNotNone(window.close_deadline)

        self.now = 1003.1
        window._tick()
        self.assertIsNone(window.close_deadline)
        self.assertTrue(window.close_failed)
        self.assertFalse(window.close_error.isHidden())
        self.assertIn("停止超时", window.close_error.text())
        self.assertTrue(window.isVisible())
        for button in (window.enable_check, window.install_button,
                       window.restore_button):
            self.assertFalse(button.isEnabled())
        self.assertEqual(len(FakeRunner.instances), 1)

        self.set_state(window, acc=False, pad=False, driving=False)
        window._tick()
        self.assertFalse(window.enable_check.isEnabled())

        self.now = 1004.0
        self.assertFalse(window.close())
        self.assertIsNotNone(window.close_deadline)
        self.assertTrue(window.close_error.isHidden())
        self.assertEqual(runner.stop_requests, 2)
        self.assertEqual(len(FakeRunner.instances), 1)

        self.now = 1007.1
        window._tick()
        self.assertIsNone(window.close_deadline)
        self.assertFalse(window.close_error.isHidden())
        self.assertTrue(window.isVisible())
        self.assertEqual(len(FakeRunner.instances), 1)

        runner.alive = False
        runner.writer = False
        self.assertTrue(window.close())
        self.assertFalse(window.isVisible())
        self.assertFalse(window.timer.isActive())
        self.assertEqual(len(FakeRunner.instances), 1)

    def test_writer_timeout_with_dead_runner_can_retry_and_auto_close(self):
        window = self.make_panel(show=True)
        runner = window.runner
        runner.alive = False
        runner.writer = True
        window._tick()
        self.assertFalse(window.enable_check.isEnabled())
        self.assertEqual(window.indicators["drive"][2].text(), "异常")

        self.assertFalse(window.close())
        self.assertEqual(window.close_deadline, 1003.0)
        self.now = 1003.2
        window._tick()
        self.assertFalse(window.close_error.isHidden())
        self.assertTrue(window.isVisible())
        self.assertTrue(window.close_failed)

        self.now = 1004.0
        self.assertFalse(window.close())
        self.assertTrue(window.close_error.isHidden())
        self.now = 1004.2
        runner.writer = False
        window._tick()
        self.assertFalse(window.isVisible())
        self.assertFalse(window.timer.isActive())
        self.assertEqual(len(FakeRunner.instances), 1)

    def test_worker_log_signal_is_delivered_on_main_thread(self):
        calls = []
        original = qt_panel.Panel._log

        def recorder(self, message):
            calls.append((threading.get_ident(), message))
            original(self, message)

        with mock.patch.object(qt_panel.Panel, "_log", recorder):
            window = self.make_panel()
            calls.clear()
            worker_ids = []

            def emit():
                worker_ids.append(threading.get_ident())
                window.log_message.emit("worker-log")

            thread = threading.Thread(target=emit)
            thread.start()
            thread.join()
            self.assertNotEqual(worker_ids[0], threading.get_ident())
            self.assertEqual(calls, [])
            for _ in range(10):
                APP.processEvents()
            self.assertEqual(
                calls, [(threading.get_ident(), "worker-log")])


class QtRunnerContractTests(unittest.TestCase):
    def test_request_stop_and_writer_alive(self):
        runtime_stub = SimpleNamespace(_driver=None, stop_called=False)

        def request_stop():
            runtime_stub.stop_called = True

        runtime_stub.request_stop = request_stop
        runner = object.__new__(qt_panel.QtRunner)
        runner._runtime = runtime_stub
        runner.request_stop()
        self.assertTrue(runtime_stub.stop_called)
        self.assertFalse(runner.writer_alive())

        runtime_stub._driver = SimpleNamespace(_thread=None)
        self.assertFalse(runner.writer_alive())
        runtime_stub._driver = SimpleNamespace(
            _thread=SimpleNamespace(is_alive=lambda: True))
        self.assertTrue(runner.writer_alive())
        runtime_stub._driver = SimpleNamespace(
            _thread=SimpleNamespace(is_alive=lambda: False))
        self.assertFalse(runner.writer_alive())


class PanelIntegrationTests(OffscreenPanelCase):
    def setUp(self):
        super().setUp()
        FakePadDriver.instances = []
        FakePadDriver.default_connected_state = True
        FakePadDriver.default_start_error = None
        FakeTelemetry.default_available = True
        self.telemetries = []

        def make_telemetry(log=None):
            item = FakeTelemetry(log)
            self.telemetries.append(item)
            return item

        self.integration_patches = [
            mock.patch.object(panel, "proxy_state",
                              return_value=("none", None)),
            mock.patch.object(runtime, "PadDriver", FakePadDriver),
            mock.patch.object(runtime, "AccTelemetry", make_telemetry),
            mock.patch.object(runtime, "HapticsEngine", FakeEngine),
            mock.patch.object(
                runtime, "config_path",
                return_value=self.tmp / "ath-runtime-config.toml"),
            mock.patch.object(runtime, "load_tuning_result",
                              return_value=(True, {})),
        ]
        for patch in self.integration_patches:
            patch.start()

    def tearDown(self):
        for window in self.panels:
            try:
                window.timer.stop()
                if getattr(window, "_proxy_thread", None) is not None:
                    window._proxy_thread.join(3.0)
                if window.runner.is_alive():
                    window.runner.request_stop()
                    window.runner.join(3.0)
                driver = getattr(window.runner._runtime, "_driver", None)
                if driver is not None:
                    driver.stuck_on_stop = False
                window.runner.writer = False
                if window.runner.is_alive() is False:
                    driver = getattr(window.runner._runtime, "_driver", None)
                    if driver is not None and driver._thread is not None:
                        driver._thread.alive = False
                if not window._closing_done:
                    window.close()
                if window._log_handler is not None:
                    window._close_logging()
                window.deleteLater()
            except Exception:
                pass
        APP.processEvents()
        for patch in reversed(self.integration_patches):
            patch.stop()
        FakePadDriver.default_connected_state = True
        FakePadDriver.default_start_error = None
        FakeTelemetry.default_available = True
        super().tearDown()

    def make_panel(self):
        window = self.track(qt_panel.Panel())
        window.show()
        self.assertTrue(wait_until(
            APP, lambda: window.runner.is_alive()
            and FakePadDriver.instances and len(self.telemetries) >= 1, 2.0))
        return window

    def wait_state(self, window, predicate, timeout=2.0):
        ok = wait_until(APP, predicate, timeout)
        window._tick()
        APP.processEvents()
        return ok

    def test_auto_enabled_rapid_toggle_and_close_while_driving(self):
        window = self.make_panel()
        runner = window.runner
        self.assertIsInstance(runner, qt_panel.QtRunner)
        self.assertEqual(len(FakePadDriver.instances), 1)
        driver = FakePadDriver.instances[0]
        telemetry = self.telemetries[0]
        self.assertTrue(window.enable_check.isChecked())
        self.assertTrue(self.wait_state(
            window, lambda: window.runner.state()["driving"]
            and window.runner.state()["pad"]
            and window.runner.state()["acc"]
            and driver.generation >= 1, 2.0))
        self.assertEqual(
            (window.indicators["drive"][1].text(),
             window.indicators["drive"][2].text()), ("●", "运行中"))
        self.assertEqual(window.indicators["drive"][1].foregroundRole(),
                         ROLE.Accent)
        self.assertEqual(window.indicators["pad"][1].text(), "●")
        self.assertEqual(window.indicators["acc"][1].text(), "●")
        self.assertEqual(window.status_label.text(), t("status_haptics_running"))

        window.enable_check.setChecked(False)
        APP.processEvents()
        self.assertFalse(window.enable_check.isChecked())
        self.assertTrue(self.wait_state(
            window, lambda: not window.runner.state()["driving"]
            and driver.zeros >= 1, 1.5))
        self.assertTrue(runner.is_alive())
        self.assertEqual(len(FakePadDriver.instances), 1)
        self.assertTrue(window.runner.state()["pad"])
        self.assertTrue(window.runner.state()["acc"])
        self.assertEqual(window.indicators["drive"][2].text(), "已关闭")
        self.assertEqual(window.status_label.text(), t("status_haptics_off"))

        before = driver.generation
        window.enable_check.setChecked(True)
        APP.processEvents()
        self.assertTrue(self.wait_state(
            window, lambda: window.runner.state()["driving"]
            and window.runner.state()["pad"]
            and window.runner.state()["acc"]
            and driver.generation > before, 1.5))
        self.assertEqual(window.indicators["drive"][2].text(), "运行中")
        runner_id = id(window.runner)
        self.assertEqual(runner_id, id(runner))
        self.assertEqual(len(FakePadDriver.instances), 1)

        # Rapid repeated toggles reuse the same runtime and writer.
        for state in (False, True, False, True, False, True):
            window.enable_check.setChecked(state)
            APP.processEvents()
        self.assertTrue(self.wait_state(
            window, lambda: window.runner.state()["driving"]
            and window.runner.state()["pad"]
            and window.runner.state()["acc"], 1.5))
        self.assertEqual(id(window.runner), runner_id)
        self.assertEqual(len(FakePadDriver.instances), 1)
        self.assertTrue(window.indicators["drive"][2].text() == "运行中")

        started = time.monotonic()
        self.assertFalse(window.close())
        self.assertTrue(window.isVisible())
        self.assertTrue(wait_until(
            APP, lambda: not window.isVisible(), 3.0))
        elapsed = time.monotonic() - started
        self.assertLess(elapsed, 3.0)
        self.assertFalse(runner.is_alive())
        self.assertTrue(driver.stopped)
        self.assertTrue(telemetry.closed)
        self.assertFalse(window.timer.isActive())

    def test_no_pad_standby_then_connect_starts_output(self):
        FakePadDriver.default_connected_state = False
        window = self.make_panel()
        driver = FakePadDriver.instances[0]
        self.assertTrue(wait_until(
            APP, lambda: window.runner.state()["driving"]
            and window.runner.state()["acc"], 2.0))
        time.sleep(0.15)
        APP.processEvents()
        self.assertEqual(driver.generation, 0)
        window._tick()
        APP.processEvents()
        self.assertEqual(window.indicators["pad"][2].text(), "等待连接")
        self.assertEqual(window.indicators["acc"][2].text(), "更新中")
        self.assertEqual(window.indicators["drive"][2].text(), "待命")
        self.assertEqual(window.status_label.text(), t("status_wait_pad"))
        self.assertTrue(window.enable_check.isChecked())

        driver.connected_state = True
        self.assertTrue(wait_until(
            APP, lambda: window.runner.state()["pad"]
            and driver.generation >= 1, 2.0))
        window._tick()
        APP.processEvents()
        self.assertEqual(window.indicators["pad"][2].text(), "已连接")
        self.assertEqual(window.indicators["drive"][2].text(), "运行中")
        self.assertEqual(window.status_label.text(), t("status_haptics_running"))

    def test_no_telemetry_keeps_zero_output_then_recovery_runs(self):
        FakeTelemetry.default_available = False
        window = self.make_panel()
        driver = FakePadDriver.instances[0]
        telemetry = self.telemetries[0]
        self.assertTrue(wait_until(
            APP, lambda: window.runner.state()["driving"]
            and not window.runner.state()["acc"], 2.0))
        time.sleep(0.15)
        APP.processEvents()
        self.assertEqual(driver.generation, 0)
        window._tick()
        APP.processEvents()
        self.assertEqual(window.indicators["acc"][2].text(), "等待游戏")
        self.assertEqual(window.indicators["drive"][2].text(), "待命")
        self.assertEqual(window.status_label.text(), t("status_wait_acc"))
        self.assertTrue(window.enable_check.isChecked())

        telemetry.available = True
        self.assertTrue(wait_until(
            APP, lambda: window.runner.state()["acc"]
            and driver.generation >= 1, 2.0))
        window._tick()
        APP.processEvents()
        self.assertEqual(window.indicators["acc"][2].text(), "更新中")
        self.assertEqual(window.indicators["drive"][2].text(), "运行中")
        self.assertEqual(window.status_label.text(), t("status_haptics_running"))

    def test_telemetry_loss_zeroes_and_recovery_resumes(self):
        window = self.make_panel()
        driver = FakePadDriver.instances[0]
        telemetry = self.telemetries[0]
        self.assertTrue(wait_until(
            APP, lambda: window.runner.state()["pad"]
            and window.runner.state()["acc"]
            and driver.generation >= 1, 2.0))
        zeros_before = driver.zeros
        telemetry.available = False
        self.assertTrue(wait_until(
            APP, lambda: driver.zeros > zeros_before
            and not window.runner.state()["acc"], 2.0))
        window._tick()
        APP.processEvents()
        self.assertEqual(window.indicators["acc"][2].text(), "等待游戏")
        self.assertEqual(window.indicators["drive"][2].text(), "待命")
        self.assertEqual(window.status_label.text(), t("status_wait_acc"))

        before = driver.generation
        telemetry.available = True
        self.assertTrue(wait_until(
            APP, lambda: window.runner.state()["acc"]
            and driver.generation > before, 2.0))
        window._tick()
        APP.processEvents()
        self.assertEqual(window.indicators["drive"][2].text(), "运行中")
        self.assertEqual(len(FakePadDriver.instances), 1)
        self.assertTrue(window.runner.is_alive())

    def test_disabled_ignores_recovery_and_reconnect_without_replay(self):
        window = self.make_panel()
        runner = window.runner
        driver = FakePadDriver.instances[0]
        telemetry = self.telemetries[0]
        self.assertTrue(wait_until(
            APP, lambda: window.runner.state()["pad"]
            and window.runner.state()["acc"]
            and driver.generation >= 1, 2.0))
        window.enable_check.setChecked(False)
        APP.processEvents()
        self.assertTrue(wait_until(
            APP, lambda: not window.runner.state()["driving"]
            and driver.zeros >= 1, 2.0))
        time.sleep(0.12)
        APP.processEvents()
        generation_off = driver.generation
        zeros_off = driver.zeros

        driver.connected_state = False
        telemetry.available = False
        self.assertTrue(wait_until(
            APP, lambda: not window.runner.state()["pad"]
            and not window.runner.state()["acc"], 2.0))
        window._tick()
        APP.processEvents()
        self.assertEqual(window.indicators["drive"][2].text(), "已关闭")
        self.assertEqual(window.indicators["pad"][2].text(), "等待连接")
        self.assertEqual(window.indicators["acc"][2].text(), "等待游戏")
        self.assertEqual(window.status_label.text(), t("status_haptics_off"))

        telemetry.available = True
        driver.connected_state = True
        self.assertTrue(wait_until(
            APP, lambda: window.runner.state()["pad"]
            and window.runner.state()["acc"], 2.0))
        time.sleep(0.25)
        APP.processEvents()
        self.assertFalse(window.runner.state()["driving"])
        self.assertFalse(window.enable_check.isChecked())
        self.assertEqual(driver.generation, generation_off)
        self.assertEqual(driver.zeros, zeros_off)
        self.assertTrue(runner.is_alive())
        window._tick()
        APP.processEvents()
        self.assertEqual(window.indicators["pad"][2].text(), "已连接")
        self.assertEqual(window.indicators["acc"][2].text(), "更新中")
        self.assertEqual(window.indicators["drive"][2].text(), "已关闭")

        # Re-enable while telemetry is absent: no stale non-zero target replay.
        telemetry.available = False
        self.assertTrue(wait_until(
            APP, lambda: not window.runner.state()["acc"], 2.0))
        window.enable_check.setChecked(True)
        APP.processEvents()
        self.assertTrue(wait_until(
            APP, lambda: window.runner.state()["driving"]
            and not window.runner.state()["acc"], 2.0))
        time.sleep(0.2)
        APP.processEvents()
        self.assertEqual(driver.generation, generation_off)
        self.assertEqual(id(window.runner), id(runner))
        self.assertEqual(len(FakePadDriver.instances), 1)

        telemetry.available = True
        self.assertTrue(wait_until(
            APP, lambda: window.runner.state()["acc"]
            and driver.generation > generation_off, 2.0))
        window._tick()
        APP.processEvents()
        self.assertEqual(window.indicators["drive"][2].text(), "运行中")
        self.assertEqual(id(window.runner), id(runner))
        self.assertEqual(len(FakePadDriver.instances), 1)

    def test_startup_failure_reports_error_and_can_retry(self):
        FakePadDriver.default_start_error = RuntimeError("boom")
        window = self.make_panel()
        runner = window.runner
        driver = FakePadDriver.instances[0]
        self.assertTrue(wait_until(
            APP, lambda: window._runtime_fault is not None, 2.0))
        window._tick()
        APP.processEvents()
        self.assertEqual(
            (window.indicators["drive"][1].text(),
             window.indicators["drive"][2].text()), ("?", "异常"))
        self.assertEqual(window.status_label.text(),
                         t("log_runtime_start_fail", "boom"))
        self.assertTrue(window.enable_check.isChecked())
        self.assertFalse(driver.started)
        self.assertEqual(driver.generation, 0)
        self.assertTrue(runner.is_alive())

        driver.start_error = None
        window.enable_check.setChecked(False)
        APP.processEvents()
        window._tick()
        self.assertEqual(window.indicators["drive"][2].text(), "已关闭")
        self.assertEqual(window.status_label.text(), t("status_haptics_off"))
        window.enable_check.setChecked(True)
        APP.processEvents()
        self.assertTrue(wait_until(
            APP, lambda: window.runner.state()["driving"]
            and window.runner.state()["pad"]
            and window.runner.state()["acc"]
            and driver.generation >= 1, 2.0))
        window._tick()
        APP.processEvents()
        self.assertEqual(window.indicators["drive"][2].text(), "运行中")
        self.assertEqual(window.status_label.text(), t("status_haptics_running"))
        self.assertEqual(id(window.runner), id(runner))
        self.assertEqual(len(FakePadDriver.instances), 1)

    def test_real_runner_idle_close_is_quick(self):
        window = self.make_panel()
        runner = window.runner
        driver = FakePadDriver.instances[0]
        telemetry = self.telemetries[0]
        started = time.monotonic()
        self.assertFalse(window.close())
        self.assertTrue(wait_until(
            APP, lambda: not window.isVisible(), 3.0))
        elapsed = time.monotonic() - started
        self.assertLess(elapsed, 1.5)
        self.assertFalse(runner.is_alive())
        self.assertTrue(driver.stopped)
        self.assertTrue(telemetry.closed)

    def test_close_immediately_after_startup(self):
        window = self.track(qt_panel.Panel())
        window.show()
        APP.processEvents()
        runner = window.runner
        started = time.monotonic()
        self.assertFalse(window.close())
        self.assertTrue(wait_until(
            APP, lambda: not window.isVisible(), 3.0))
        self.assertLess(time.monotonic() - started, 3.0)
        self.assertFalse(runner.is_alive())
        self.assertLessEqual(len(FakePadDriver.instances), 1)
        for driver in FakePadDriver.instances:
            self.assertTrue(driver.stopped)
        self.assertLessEqual(len(self.telemetries), 1)
        for telemetry in self.telemetries:
            self.assertTrue(telemetry.closed)

    def test_real_runner_writer_timeout_retry(self):
        window = self.make_panel()
        runner = window.runner
        driver = FakePadDriver.instances[0]
        driver.stuck_on_stop = True
        started = time.monotonic()
        self.assertFalse(window.close())
        self.assertTrue(window.isVisible())
        self.assertTrue(wait_until(
            APP, lambda: not runner.is_alive(), 2.0))
        self.assertTrue(runner.writer_alive())
        self.assertTrue(wait_until(
            APP, lambda: not window.close_error.isHidden(), 4.0))
        elapsed = time.monotonic() - started
        self.assertGreaterEqual(elapsed, 2.9)
        self.assertLess(elapsed, 4.0)
        self.assertIn("停止超时", window.close_error.text())
        self.assertTrue(window.isVisible())
        self.assertTrue(window.close_failed)
        self.assertFalse(window.enable_check.isEnabled())
        self.assertFalse(window.install_button.isEnabled())
        self.assertFalse(window.restore_button.isEnabled())

        self.assertFalse(window.close())
        self.assertTrue(window.close_error.isHidden())
        self.assertIsNotNone(window.close_deadline)
        driver._thread.alive = False
        self.assertTrue(wait_until(
            APP, lambda: not window.isVisible(), 1.0))
        self.assertFalse(window.timer.isActive())


if __name__ == "__main__":
    unittest.main(verbosity=2)
