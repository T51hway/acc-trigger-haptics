"""Isolated Qt full-panel feature tests (no ACC, HID, or real proxy files)."""

import contextlib
import io
import json
import os
import sys
import tempfile
import threading
import tomllib
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QPalette  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

import haptics_engine  # noqa: E402
import panel  # noqa: E402
import qt_panel  # noqa: E402
from haptics_engine import TUNING_RANGES  # noqa: E402
from i18n import get_language, set_language, t  # noqa: E402
from qt_panel_fakes import FakeRunner, wait_until  # noqa: E402
from version import VERSION  # noqa: E402

APP = QApplication.instance() or QApplication([])
assert APP.setStyle("windows11") is not None
set_language("zh")
MAIN_THREAD = threading.get_ident()
_DEFAULT_ACC = object()


class OffscreenPanelCase(unittest.TestCase):
    def setUp(self):
        FakeRunner.instances = []
        set_language("zh")
        self.temp = tempfile.TemporaryDirectory()
        self.tmp = Path(self.temp.name)
        self.config_path = self.tmp / "tuning.toml"
        self.log_path = self.tmp / "panel.log"
        self.settings_path = self.tmp / "panel-settings.json"
        self.proxy_state = ("none", None)
        self.patches = [
            mock.patch.object(panel, "LOG_PATH", self.log_path),
            mock.patch.object(panel, "SETTINGS_PATH", self.settings_path),
            mock.patch.object(
                panel, "config_path", side_effect=lambda: self.config_path),
            mock.patch.object(qt_panel, "system_language", return_value="zh"),
            mock.patch.object(qt_panel, "QtRunner", FakeRunner),
            mock.patch.object(
                panel, "proxy_state",
                side_effect=lambda folder=None: self.proxy_state),
        ]
        for patch in self.patches:
            patch.start()
        self.panels = []

    def tearDown(self):
        for window in list(self.panels):
            self.close_panel(window)
        APP.processEvents()
        for patch in reversed(self.patches):
            patch.stop()
        self.temp.cleanup()
        set_language("zh")

    def make_panel(self, show=True):
        window = qt_panel.Panel()
        self.panels.append(window)
        if show:
            window.show()
            APP.processEvents()
        return window

    def close_panel(self, window):
        window.timer.stop()
        window.runner.alive = False
        window.runner.writer = False
        if getattr(window, "_proxy_thread", None) is not None:
            window._proxy_thread.join(3.0)
        if not window._closing_done:
            window.close()
            APP.processEvents()
        if window._log_handler is not None:
            window._close_logging()
        if window in self.panels:
            self.panels.remove(window)
        window.deleteLater()

    def read_log(self):
        return self.log_path.read_text(encoding="utf-8")


class FullPanelInitializationTests(OffscreenPanelCase):
    def test_full_panel_initializes_and_exits_cleanly(self):
        window = self.make_panel()
        self.assertEqual(window.windowTitle(), "ACC Trigger Haptics")
        self.assertEqual(len(window.sliders), 6)
        self.assertEqual(len(window.edits), 6)
        self.assertEqual(list(window.sliders), list(qt_panel.PARAM_KEYS))
        self.assertEqual(window.status_title.text(), t("group_status"))
        self.assertEqual(window.tuning_title.text(), t("qt_group_tuning"))
        self.assertEqual(window.tuning_title.text(), "手感")
        self.assertEqual(window.tuning_title.toolTip(),
                         t("qt_tuning_tooltip"))
        for key in qt_panel.PARAM_KEYS:
            self.assertEqual(window.sliders[key].toolTip(),
                             t("qt_tuning_tooltip"))
            self.assertEqual(window.edits[key].toolTip(),
                             t("qt_tuning_tooltip"))
        defaults = {
            "grip_road": "1.00", "trigger_floor": "1.00",
            "throttle_floor": "1.00", "trigger_event": "0.75",
            "understeer_gain": "1.00", "loss_gain": "1.00",
        }
        slider_defaults = {
            "grip_road": 1000, "trigger_floor": 1000,
            "throttle_floor": 1000, "trigger_event": 750,
            "understeer_gain": 1000, "loss_gain": 1000,
        }
        max_labels = {
            "grip_road": "4.00×", "trigger_floor": "1.80×",
            "throttle_floor": "2.30×", "trigger_event": "1.00",
            "understeer_gain": "1.50×", "loss_gain": "1.50×",
        }
        for key in qt_panel.PARAM_KEYS:
            low, high = TUNING_RANGES[key]
            self.assertEqual(window.param_labels[key].text(),
                             t(panel.LABEL_KEYS[key]))
            self.assertEqual(window.edits[key].text(), defaults[key])
            self.assertEqual(window.sliders[key].value(), slider_defaults[key])
            span = panel.SLIDER_SPAN if key in panel.GAIN_KEYS else high
            self.assertEqual(window.sliders[key].maximum(),
                             int(round(span * qt_panel.SLIDER_SCALE)))
            self.assertEqual(window.min_labels[key].text(), "0")
            self.assertEqual(window.max_labels[key].text(), max_labels[key])
            self.assertEqual(window.suffix_labels[key].text(),
                             "×" if key in panel.GAIN_KEYS else "")
        self.assertFalse(hasattr(window, "start_button"))
        self.assertFalse(hasattr(window, "stop_button"))
        self.assertEqual(window.enable_check.text(), t("qt_enable_haptics"))
        self.assertTrue(window.enable_check.isChecked())
        self.assertTrue(window.enable_check.isEnabled())
        self.assertEqual(window.enable_check.toolTip(),
                         t("qt_tuning_tooltip"))
        self.assertEqual(len(FakeRunner.instances), 1)
        self.assertEqual(window.runner.drive_requests, [True])
        self.assertTrue(window.runner.started)
        self.assertEqual(window.install_button.text(), t("btn_install"))
        self.assertEqual(window.restore_button.text(), t("btn_restore"))
        self.assertTrue(window.install_button.isEnabled())
        self.assertTrue(window.restore_button.isEnabled())
        self.assertEqual(window.lang_box.currentData(), "zh")
        self.assertEqual(window.lang_box.currentText(), t("lang_zh"))
        self.assertEqual(window.version_label.text(), "v%s" % VERSION)
        self.assertIn("panel.log", window.log_label.text())
        self.assertTrue(window.log_label.toolTip().endswith("panel.log"))
        self.assertEqual(window.status_label.text(), t("status_wait_pad"))
        self.assertEqual(window.indicators["drive"][2].text(), "待命")
        self.assertTrue(self.log_path.exists())
        self.assertIn(t("log_started", VERSION), self.read_log())
        self.assertLess(window.minimumSizeHint().height(), 680)
        self.assertGreaterEqual(window.minimumSizeHint().width(), 440)

        # Closing with a live runner waits, then logs exit and stops timers.
        self.assertFalse(window.close())
        self.assertTrue(window.timer.isActive())
        window.runner.alive = False
        window._tick()
        self.assertFalse(window.isVisible())
        self.assertFalse(window.timer.isActive())
        self.assertTrue(window._closing_done)
        self.assertIn(t("log_exit"), self.read_log())
        self.assertIsNone(window._log_handler)

    def test_window_icon_and_messagebox_button_translation(self):
        window = self.make_panel()
        self.assertFalse(window.windowIcon().isNull())
        box = QMessageBox(
            QMessageBox.Icon.Information, "Title", "Body",
            QMessageBox.StandardButton.Ok)
        self.assertEqual(
            box.button(QMessageBox.StandardButton.Ok).text(), "确定")
        box.deleteLater()
        window.lang_box.setCurrentIndex(window.lang_box.findData("en"))
        APP.processEvents()
        box = QMessageBox(
            QMessageBox.Icon.Warning, "Title", "Body",
            QMessageBox.StandardButton.Ok)
        self.assertEqual(
            box.button(QMessageBox.StandardButton.Ok).text(), "OK")
        box.deleteLater()
        window.lang_box.setCurrentIndex(window.lang_box.findData("zh"))
        APP.processEvents()
        box = QMessageBox(
            QMessageBox.Icon.Critical, "Title", "Body",
            QMessageBox.StandardButton.Ok)
        self.assertEqual(
            box.button(QMessageBox.StandardButton.Ok).text(), "确定")
        box.deleteLater()

    def test_status_prompt_follows_snapshot_and_errors_are_not_overwritten(self):
        window = self.make_panel(show=False)
        self.assertEqual(window.status_label.text(), t("status_wait_pad"))

        window.runner.state_dict.update(acc=False, pad=True, driving=True)
        window._tick()
        self.assertEqual(window.status_label.text(), t("status_wait_acc"))
        full = t("log_prefix_telemetry", "12:34:56", t("tel_open_missing"))
        window._log(full)
        self.assertEqual(window.status_label.text(), t("status_wait_acc"))
        self.assertIn(full, self.read_log())

        window.runner.state_dict.update(acc=True, pad=True, driving=True)
        window._tick()
        self.assertEqual(window.status_label.text(),
                         t("status_haptics_running"))
        full = t("log_prefix_telemetry", "12:34:56", t("tel_connected"))
        window._log(full)
        self.assertIn(full, self.read_log())

        # Errors that need user action must remain visible, not be replaced.
        denied = t("log_prefix_telemetry", "12:34:56", t("tel_open_denied"))
        window._log(denied)
        self.assertEqual(window.status_label.text(), denied)
        self.assertIn(denied, self.read_log())
        window.runner.state_dict.update(acc=False, pad=True, driving=True)
        for _ in range(20):
            window._tick()
        self.assertEqual(window.status_label.text(), denied)

        # Switching language keeps the error text translated at source and the
        # ordinary waiting state resumes after the error source disappears.
        full = t("log_prefix_telemetry", "12:34:57", t("tel_open_missing"))
        window._log(full)
        window.lang_box.setCurrentIndex(window.lang_box.findData("en"))
        APP.processEvents()
        english_full = t(
            "log_prefix_telemetry", "12:34:56", t("tel_open_missing"))
        window._log(english_full)
        self.assertIn(english_full, self.read_log())
        self.assertEqual(window.indicators["acc"][2].text(), "waiting for game")

    def test_proxy_polling_cache_respects_ttl_and_invalidation(self):
        calls = []
        value = {"state": ("none", None)}

        def fake_proxy_state(folder=None):
            calls.append(threading.get_ident())
            return value["state"]

        now = [100.0]
        with mock.patch.object(panel, "proxy_state",
                               side_effect=fake_proxy_state), \
                mock.patch.object(qt_panel, "monotonic",
                                  new=lambda: now[0]):
            window = qt_panel.Panel()
            self.panels.append(window)
            window.timer.stop()
            self.assertEqual(len(calls), 1)
            for _ in range(10):
                window._tick()
            self.assertEqual(len(calls), 1)
            now[0] = 100.5
            window._tick()
            self.assertEqual(len(calls), 1)
            now[0] = 101.1
            window._tick()
            self.assertEqual(len(calls), 2)
            value["state"] = ("ours", "xinput1_3.dll")
            window._invalidate_proxy_cache()
            window._tick()
            self.assertEqual(len(calls), 3)
            self.assertEqual(window.indicators["proxy"][2].text(), "已安装")
            window.enable_check.setChecked(False)
            APP.processEvents()
            window.enable_check.setChecked(True)
            APP.processEvents()
            self.assertEqual(len(calls), 4)
            self.assertEqual(len(set(calls)), 1)
            self.close_panel(window)

    def test_fonts_language_family_regular_and_title_size(self):
        window = self.make_panel(show=False)
        self.assertEqual(APP.styleSheet(), "")
        self.assertEqual(window.styleSheet(), "")
        from PySide6.QtGui import QFont
        self.assertEqual(APP.font().families()[0], "Microsoft YaHei UI")
        self.assertEqual(int(APP.font().weight()), 400)
        self.assertEqual(APP.font().hintingPreference(),
                         QFont.HintingPreference.PreferNoHinting)
        self.assertEqual(window.status_title.font().hintingPreference(),
                         QFont.HintingPreference.PreferNoHinting)
        self.assertEqual(window.status_title.font().pointSizeF(),
                         APP.font().pointSizeF() + qt_panel.TITLE_POINT_DELTA)
        self.assertEqual(int(window.status_title.font().weight()), 400)
        self.assertEqual(window.status_title.font().families()[0],
                         "Microsoft YaHei UI")
        self.assertEqual(
            window.param_labels["grip_road"].font().pointSizeF(),
            APP.font().pointSizeF())
        self.assertEqual(int(window.param_labels["grip_road"].font().weight()),
                         400)

        window.lang_box.setCurrentIndex(window.lang_box.findData("en"))
        APP.processEvents()
        self.assertEqual(APP.font().families()[0], "Segoe UI")
        self.assertEqual(
            window.param_labels["grip_road"].font().pointSizeF(),
            APP.font().pointSizeF())
        self.assertEqual(window.status_title.font().families()[0], "Segoe UI")
        self.assertEqual(int(window.status_title.font().weight()), 400)
        self.assertEqual(window.status_title.font().pointSizeF(),
                         APP.font().pointSizeF() + qt_panel.TITLE_POINT_DELTA)

        window.lang_box.setCurrentIndex(window.lang_box.findData("zh"))
        APP.processEvents()
        self.assertEqual(APP.font().families()[0], "Microsoft YaHei UI")
        self.assertEqual(
            window.param_labels["grip_road"].font().pointSizeF(),
            APP.font().pointSizeF())
        self.close_panel(window)


class TuningTests(OffscreenPanelCase):
    def test_six_groups_adjust_save_and_read_back_preserving_toml(self):
        original = (
            "# keep header\n"
            "grip_road = 1.00 # keep inline comment\n"
            "trigger_floor = 1.00\n"
            "throttle_floor = 1.00\n"
            "trigger_event = 0.75\n"
            "understeer_gain = 1.00\n"
            "loss_gain = 1.00\n"
            "custom_note = \"hello\"\n"
            "\n[other]\nvalue = 9\n"
        )
        self.config_path.write_text(original, encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            window = self.make_panel()

        window.edits["grip_road"].setText("2.25")
        window._commit_entry("grip_road")
        window.edits["trigger_floor"].setText("1.25")
        window._commit_entry("trigger_floor")
        # 1.50 on the piecewise throttle slider (1 + 0.5 / 1.3 = 1.3846).
        window.sliders["throttle_floor"].setValue(1385)
        window._flush_values()
        window.sliders["trigger_event"].setValue(500)
        window._flush_values()
        window.edits["understeer_gain"].setText("0,8")
        window._commit_entry("understeer_gain")
        window.edits["loss_gain"].setText("1.40×")
        window._commit_entry("loss_gain")

        expected_texts = {
            "grip_road": "2.25", "trigger_floor": "1.25",
            "throttle_floor": "1.50", "trigger_event": "0.50",
            "understeer_gain": "0.80", "loss_gain": "1.40",
        }
        for key, text in expected_texts.items():
            self.assertEqual(window.edits[key].text(), text)

        updated = self.config_path.read_text(encoding="utf-8")
        self.assertIn("# keep header", updated)
        self.assertIn("# keep inline comment", updated)
        self.assertIn('custom_note = "hello"', updated)
        self.assertIn("[other]", updated)
        self.assertIn("value = 9", updated)
        parsed = tomllib.loads(updated)
        expected = {
            "grip_road": 2.25, "trigger_floor": 1.25,
            "throttle_floor": 1.50, "trigger_event": 0.50,
            "understeer_gain": 0.80, "loss_gain": 1.40,
        }
        for key, value in expected.items():
            self.assertAlmostEqual(parsed[key], value, places=2)
        self.assertEqual(parsed["other"]["value"], 9)
        loaded = haptics_engine.load_tuning_result(
            self.config_path, report=lambda _message: None)[1]
        for key, value in expected.items():
            self.assertAlmostEqual(loaded[key], value, places=2)

        self.close_panel(window)
        with contextlib.redirect_stdout(io.StringIO()):
            second = self.make_panel(show=False)
        self.assertEqual(second.edits["grip_road"].text(), "2.25")
        self.assertEqual(second.edits["trigger_event"].text(), "0.50")
        self.assertEqual(second.edits["loss_gain"].text(), "1.40")
        self.assertEqual(self.config_path.read_text(encoding="utf-8"), updated)

    def test_slider_debounce_and_exit_flush_write_once(self):
        calls = []
        original_save = panel.save_values

        def counted(path, values):
            calls.append((Path(path), dict(values)))
            return original_save(path, values)

        with mock.patch.object(panel, "save_values", side_effect=counted):
            window = self.make_panel(show=False)
            slider = window.sliders["trigger_event"]
            slider.setValue(100)
            slider.setValue(200)
            slider.setValue(300)
            APP.processEvents()
            self.assertEqual(window.edits["trigger_event"].text(), "0.30")
            self.assertEqual(calls, [])
            self.assertTrue(window._write_timer.isActive())
            self.assertTrue(wait_until(
                APP, lambda: not window._write_timer.isActive(), 1.5))
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][1], {"trigger_event": 0.30})
            parsed = tomllib.loads(
                self.config_path.read_text(encoding="utf-8"))
            self.assertEqual(parsed["trigger_event"], 0.30)

            # Pending write is flushed immediately when close is requested.
            slider.setValue(600)
            self.assertEqual(window.edits["trigger_event"].text(), "0.60")
            self.assertEqual(len(calls), 1)
            self.assertFalse(window.close())
            self.assertEqual(window.close_deadline is not None, True)
            self.assertEqual(len(calls), 2)
            self.assertEqual(calls[1][1], {"trigger_event": 0.60})
            self.assertFalse(window._write_timer.isActive())
            parsed = tomllib.loads(
                self.config_path.read_text(encoding="utf-8"))
            self.assertEqual(parsed["trigger_event"], 0.60)

            self.close_panel(window)

    def test_entry_keys_validation_clamps_and_flash_feedback(self):
        window = self.make_panel()
        edit = window.edits["trigger_event"]
        slider = window.sliders["trigger_event"]

        # Return commits without activating the window's default Start button.
        edit.setText("0,50")
        QTest.keyClick(edit, Qt.Key.Key_Return)
        APP.processEvents()
        self.assertEqual(edit.text(), "0.50")
        self.assertEqual(slider.value(), 500)
        self.assertEqual(window.runner.drive_requests, [True])
        parsed = tomllib.loads(self.config_path.read_text(encoding="utf-8"))
        self.assertEqual(parsed["trigger_event"], 0.50)

        # Escape restores the current slider value without writing.
        edit.setText("0.90")
        QTest.keyClick(edit, Qt.Key.Key_Escape)
        APP.processEvents()
        self.assertEqual(edit.text(), "0.50")
        self.assertEqual(slider.value(), 500)

        # Non-numeric input reverts, flashes error color and logs a warning.
        edit.setText("abc")
        window._commit_entry("trigger_event")
        self.assertEqual(edit.text(), "0.50")
        self.assertEqual(slider.value(), 500)
        self.assertTrue(window._flash_timers["trigger_event"].isActive())
        self.assertEqual(
            edit.palette().color(QPalette.ColorRole.Text).name(),
            qt_panel.Panel._flash_color(window, "error").name())
        self.assertIn(t("log_value_bad", t(panel.LABEL_KEYS["trigger_event"])),
                      window.status_label.text())
        window._clear_flash("trigger_event")
        self.assertFalse(window._flash_timers["trigger_event"].isActive())

        # Non-finite input is rejected the same way.
        edit.setText("nan")
        window._commit_entry("trigger_event")
        self.assertEqual(edit.text(), "0.50")
        self.assertIn(t("log_value_bad", t(panel.LABEL_KEYS["trigger_event"])),
                      window.status_label.text())

        # Above-range input clamps to the max and logs the max message.
        edit.setText("9")
        window._commit_entry("trigger_event")
        self.assertEqual(edit.text(), "1.00")
        self.assertEqual(slider.value(), 1000)
        self.assertTrue(window._flash_timers["trigger_event"].isActive())
        self.assertEqual(
            edit.palette().color(QPalette.ColorRole.Text).name(),
            qt_panel.Panel._flash_color(window, "warning").name())
        self.assertIn(
            t("log_value_max", t(panel.LABEL_KEYS["trigger_event"]), "1.00"),
            window.status_label.text())
        parsed = tomllib.loads(self.config_path.read_text(encoding="utf-8"))
        self.assertEqual(parsed["trigger_event"], 1.00)

        # Below-range input clamps to zero and logs the minimum message.
        edit.setText("-3")
        window._commit_entry("trigger_event")
        self.assertEqual(edit.text(), "0.00")
        self.assertEqual(slider.value(), 0)
        self.assertIn(t("log_value_min", t(panel.LABEL_KEYS["trigger_event"])),
                      window.status_label.text())
        parsed = tomllib.loads(self.config_path.read_text(encoding="utf-8"))
        self.assertEqual(parsed["trigger_event"], 0.00)


class LanguageTests(OffscreenPanelCase):
    def test_language_switch_refreshes_and_persists(self):
        self.settings_path.write_text(
            json.dumps({"language": "zh", "other": "keep"}),
            encoding="utf-8")
        self.proxy_state = ("ours", "xinput1_3.dll")
        window = self.make_panel()
        window.runner.state_dict.update(acc=True, pad=True, driving=True)
        window._tick()
        self.assertEqual(window.indicators["proxy"][2].text(), "已安装")

        window.lang_box.setCurrentIndex(window.lang_box.findData("en"))
        APP.processEvents()
        self.assertEqual(get_language(), "en")
        saved = json.loads(self.settings_path.read_text(encoding="utf-8"))
        self.assertEqual(saved, {"language": "en", "other": "keep"})
        self.assertEqual(window.status_title.text(), "Status")
        self.assertEqual(window.tuning_title.text(), "Feel")
        self.assertEqual(window.enable_check.text(), "Enable haptics")
        self.assertTrue(window.enable_check.isChecked())
        self.assertEqual(window.tuning_title.toolTip(),
                         t("qt_tuning_tooltip"))
        self.assertEqual(window.param_labels["loss_gain"].text(),
                         "Loss of control")
        self.assertEqual(window.install_button.text(), "Install takeover")
        self.assertEqual(window.restore_button.text(), "Restore native")
        self.assertEqual(window.log_label.text(), "Log: panel.log")
        self.assertEqual(window.status_label.text(),
                         t("log_language", "English"))
        self.assertEqual(window.indicators["proxy"][0].text(), "Proxy DLL")
        self.assertEqual(window.indicators["proxy"][2].text(), "installed")
        self.assertEqual(window.indicators["pad"][2].text(), "connected")
        self.assertEqual(window.indicators["acc"][2].text(), "live")
        self.assertEqual(window.indicators["drive"][2].text(), "running")
        self.assertEqual(window.edits["trigger_event"].text(), "0.75")

        self.close_panel(window)
        restarted = self.make_panel(show=False)
        self.assertEqual(get_language(), "en")
        self.assertEqual(restarted.enable_check.text(), "Enable haptics")
        self.assertTrue(restarted.enable_check.isChecked())
        self.assertEqual(restarted.lang_box.currentData(), "en")
        restarted.lang_box.setCurrentIndex(restarted.lang_box.findData("zh"))
        APP.processEvents()
        self.assertEqual(get_language(), "zh")
        self.assertEqual(restarted.enable_check.text(), "启用震动")
        saved = json.loads(self.settings_path.read_text(encoding="utf-8"))
        self.assertEqual(saved, {"language": "zh", "other": "keep"})


class ProxyActionTests(OffscreenPanelCase):
    def setUp(self):
        super().setUp()
        self.acc_dir = self.tmp / "ACC" / "Win64"
        self.acc_dir.mkdir(parents=True)
        self.source = self.tmp / "tools" / "xinput_proxy" / "xinput1_3.dll"
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(b"MZ fake proxy")
        self.local_source = self.tmp / "local" / "xinput1_3.dll"

    def install_context(self, stack, *, acc_bin=_DEFAULT_ACC,
                        acc_running=False, source=None, install_proxy=None,
                        restore_proxy=None, proxy_state=("none", None)):
        stack.enter_context(mock.patch.object(
            panel, "PROXY_SOURCE", source or self.source))
        stack.enter_context(mock.patch.object(
            panel, "PROXY_LOCAL", self.local_source))
        effective_acc_bin = (self.acc_dir if acc_bin is _DEFAULT_ACC
                             else acc_bin)
        stack.enter_context(mock.patch.object(
            panel, "acc_bin", return_value=effective_acc_bin))
        stack.enter_context(mock.patch.object(
            panel, "acc_running", return_value=acc_running))
        self.proxy_state = proxy_state
        stack.enter_context(mock.patch.object(
            panel, "proxy_state",
            side_effect=lambda folder=None: self.proxy_state))
        if install_proxy is not None:
            stack.enter_context(mock.patch.object(
                panel, "install_proxy", new=install_proxy))
        if restore_proxy is not None:
            stack.enter_context(mock.patch.object(
                panel, "restore_proxy", new=restore_proxy))
        dialogs = {"critical": [], "warning": [], "information": []}
        for kind in dialogs:
            def record(parent, title, body, _kind=kind):
                dialogs[_kind].append(
                    (parent, title, body, threading.get_ident()))
                return QMessageBox.StandardButton.Ok
            stack.enter_context(mock.patch.object(
                QMessageBox, kind, side_effect=record))
        return dialogs

    def wait_proxy_done(self, window):
        self.assertTrue(wait_until(
            APP, lambda: not window._proxy_busy
            and window._proxy_thread is None, 2.0))

    def test_install_worker_is_off_main_thread_and_mutually_exclusive(self):
        started = threading.Event()
        release = threading.Event()
        calls = []
        restore_calls = []

        def fake_install(folder, source):
            calls.append((threading.get_ident(), Path(folder), Path(source)))
            started.set()
            if not release.wait(3.0):
                raise RuntimeError("test release timeout")
            self.proxy_state = ("ours", str(self.acc_dir / "xinput1_3.dll"))
            return {"upgraded": False, "backup_preserved": True}

        def fake_restore(folder):
            restore_calls.append(folder)
            return {"action": "renamed"}

        with ExitStack() as stack:
            dialogs = self.install_context(
                stack, install_proxy=fake_install,
                restore_proxy=fake_restore)
            window = self.make_panel()
            window.install_button.click()
            self.assertFalse(window.install_button.isEnabled())
            self.assertFalse(window.restore_button.isEnabled())
            self.assertTrue(window._proxy_busy)
            self.assertTrue(started.wait(2.0))
            self.assertEqual(len(calls), 1)
            self.assertNotEqual(calls[0][0], MAIN_THREAD)
            self.assertEqual(calls[0][1], self.acc_dir)
            self.assertEqual(calls[0][2], self.source)
            # Restore is ignored while install is in flight.
            window._restore()
            APP.processEvents()
            self.assertEqual(restore_calls, [])
            self.assertEqual(len(calls), 1)
            # GUI loop remains responsive while worker waits.
            window._tick()
            self.assertEqual(window.indicators["proxy"][1].text(), "○")
            release.set()
            self.wait_proxy_done(window)
            self.assertEqual(restore_calls, [])
            self.assertTrue(window.install_button.isEnabled())
            self.assertTrue(window.restore_button.isEnabled())
            self.assertEqual(window.indicators["proxy"][1].text(), "●")
            self.assertEqual(window.indicators["proxy"][2].text(), "已安装")
            log_text = self.read_log()
            self.assertIn(t("log_installed"), log_text)
            self.assertIn(
                t("log_backup_preserved",
                  str(self.acc_dir / panel.PROXY_BACKUP)), log_text)
            self.assertEqual(dialogs, {
                "critical": [], "warning": [], "information": []})
            self.close_panel(window)

    def test_close_waits_for_proxy_worker_and_skips_late_dialog(self):
        started = threading.Event()
        release = threading.Event()

        def fake_install(folder, source):
            started.set()
            if not release.wait(3.0):
                raise RuntimeError("test release timeout")
            return {"upgraded": False, "backup_preserved": False}

        with ExitStack() as stack:
            dialogs = self.install_context(stack, install_proxy=fake_install)
            window = self.make_panel()
            window.install_button.click()
            self.assertTrue(started.wait(2.0))
            window.runner.alive = False
            window.runner.writer = False
            self.assertFalse(window.close())
            self.assertIsNotNone(window.close_deadline)
            self.assertFalse(window.install_button.isEnabled())
            self.assertFalse(window.restore_button.isEnabled())
            self.assertTrue(window.isVisible())
            release.set()
            self.assertTrue(wait_until(
                APP, lambda: not window.isVisible(), 2.0))
            self.assertTrue(window._closing_done)
            self.assertFalse(window.timer.isActive())
            self.assertIn(t("log_installed"), self.read_log())
            self.assertIn(t("log_exit"), self.read_log())
            self.assertEqual(dialogs, {
                "critical": [], "warning": [], "information": []})

    def test_install_and_restore_error_and_result_paths(self):
        cases = [
            {
                "name": "install_no_acc",
                "action": "install",
                "acc_bin": None,
                "expect_dialog": (
                    "critical", "dlg_no_acc_title", "dlg_no_acc_short", ()),
            },
            {
                "name": "install_acc_running",
                "action": "install",
                "acc_running": True,
                "expect_dialog": (
                    "warning", "dlg_running_title", "dlg_running_body", ()),
            },
            {
                "name": "install_missing_source",
                "action": "install",
                "source": self.tmp / "missing" / "xinput1_3.dll",
                "expect_dialog": (
                    "critical", "dlg_missing_title", "dlg_missing_body", ()),
            },
            {
                "name": "install_unknown_dll",
                "action": "install",
                "install_raises": panel.ProxyError(
                    "dlg_unknown_title", "dlg_unknown_install_body",
                    r"C:\game\Win64\xinput1_3.dll"),
                "expect_dialog": (
                    "critical", "dlg_unknown_title",
                    "dlg_unknown_install_body",
                    (r"C:\game\Win64\xinput1_3.dll",)),
            },
            {
                "name": "install_permission_denied",
                "action": "install",
                "install_raises": PermissionError("denied"),
                "expect_dialog": (
                    "critical", "dlg_denied_title", "dlg_denied_body", ()),
            },
            {
                "name": "install_copy_fail",
                "action": "install",
                "install_raises": RuntimeError("boom"),
                "expect_dialog": (
                    "critical", "dlg_copy_fail_title", None, "boom"),
            },
            {
                "name": "restore_renamed",
                "action": "restore",
                "restore_result": {"action": "renamed"},
                "expect_log": ("log_restored", ()),
                "expect_dialog": None,
            },
            {
                "name": "restore_nothing",
                "action": "restore",
                "restore_result": {"action": "nothing"},
                "expect_log": ("log_nothing_to_restore", ()),
                "expect_dialog": None,
            },
            {
                "name": "restore_moved",
                "action": "restore",
                "restore_result": {
                    "action": "moved",
                    "target": r"C:\game\Win64\xinput1_3.dll.old",
                    "kept_backup": r"C:\game\Win64\xinput1_3.dll.off",
                },
                "expect_log": (
                    "log_restored_moved",
                    (r"C:\game\Win64\xinput1_3.dll.old",
                     r"C:\game\Win64\xinput1_3.dll.off")),
                "expect_dialog": (
                    "information", "dlg_backup_kept_title",
                    "dlg_backup_kept_body",
                    (r"C:\game\Win64\xinput1_3.dll.old",
                     r"C:\game\Win64\xinput1_3.dll.off")),
            },
            {
                "name": "restore_unknown_dll",
                "action": "restore",
                "restore_raises": panel.ProxyError(
                    "dlg_unknown_title", "dlg_unknown_restore_body",
                    r"C:\game\Win64\xinput1_3.dll"),
                "expect_dialog": (
                    "critical", "dlg_unknown_title",
                    "dlg_unknown_restore_body",
                    (r"C:\game\Win64\xinput1_3.dll",)),
            },
            {
                "name": "restore_fail",
                "action": "restore",
                "restore_raises": RuntimeError("boom2"),
                "expect_dialog": (
                    "critical", "dlg_restore_fail_title", None, "boom2"),
            },
        ]
        for case in cases:
            with self.subTest(case["name"]):
                self.log_path.unlink(missing_ok=True)
                with ExitStack() as stack:
                    acc_running = case.get("acc_running", False)
                    acc_bin = case.get("acc_bin", _DEFAULT_ACC)
                    source = case.get("source", self.source)
                    if case["action"] == "install":
                        if "install_raises" in case:
                            install_proxy = mock.Mock(
                                side_effect=case["install_raises"])
                        else:
                            install_proxy = mock.Mock(return_value={
                                "upgraded": False,
                                "backup_preserved": False,
                            })
                        restore_proxy = None
                    else:
                        install_proxy = None
                        if "restore_raises" in case:
                            restore_proxy = mock.Mock(
                                side_effect=case["restore_raises"])
                        else:
                            restore_proxy = mock.Mock(
                                return_value=case.get(
                                    "restore_result", {"action": "renamed"}))
                    dialogs = self.install_context(
                        stack, acc_bin=acc_bin, acc_running=acc_running,
                        source=source, install_proxy=install_proxy,
                        restore_proxy=restore_proxy, proxy_state=("none", None))
                    window = self.make_panel()
                    if case["action"] == "install":
                        window.install_button.click()
                    else:
                        window.restore_button.click()
                    self.wait_proxy_done(window)
                    APP.processEvents()
                    expected = case.get("expect_dialog")
                    if expected is None:
                        self.assertEqual(
                            dialogs["critical"] + dialogs["warning"]
                            + dialogs["information"], [])
                    else:
                        kind, title_key, body_key, body_args = expected
                        self.assertEqual(len(dialogs[kind]), 1)
                        parent, title, body, thread_id = dialogs[kind][0]
                        self.assertIs(parent, window)
                        self.assertEqual(thread_id, MAIN_THREAD)
                        self.assertEqual(title, t(title_key))
                        if body_key is not None:
                            self.assertEqual(
                                body, t(body_key, *body_args))
                        else:
                            self.assertEqual(body, body_args)
                    if case["action"] == "install" and case["name"] in (
                            "install_acc_running", "install_no_acc",
                            "install_missing_source"):
                        install_proxy.assert_not_called()
                    if "expect_log" in case:
                        key, args = case["expect_log"]
                        self.assertIn(t(key, *args), self.read_log())
                    if (case["action"] == "restore"
                            and case["name"] == "restore_nothing"):
                        self.assertEqual(
                            window.indicators["proxy"][1].text(), "○")
                    self.close_panel(window)


if __name__ == "__main__":
    unittest.main(verbosity=2)
