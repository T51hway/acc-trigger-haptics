"""Windows 11 Qt panel for ACC Trigger Haptics."""

import logging
import math
import re
import sys
import threading
from pathlib import Path
from time import monotonic

from PySide6.QtCore import QLibraryInfo, Qt, QTimer, QTranslator, Signal, Slot
from PySide6.QtGui import QColor, QFont, QIcon, QPalette
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QPushButton, QSlider, QVBoxLayout, QWidget,
)

import panel
from haptics_engine import TUNING_RANGES
from i18n import get_language, set_language, system_language, t
from version import VERSION

SLIDER_SCALE = 1000.0
PARAM_KEYS = tuple(key for key, _label, _top in panel.SLIDERS)
PROXY_CACHE_SECONDS = 1.0
TITLE_POINT_DELTA = 1.5
TRANSIENT_STATUS_SECONDS = 2.0
FONT_FAMILIES = {
    "zh": ["Microsoft YaHei UI", "Segoe UI"],
    "en": ["Segoe UI", "Microsoft YaHei UI"],
}
_QT_TRANSLATOR = None


def apply_panel_font(language=None):
    """Use the language's native family at regular weight without QSS."""
    app = QApplication.instance()
    if app is None:
        return None
    font = QFont(app.font())
    font.setFamilies(FONT_FAMILIES.get(language or get_language(),
                                       FONT_FAMILIES["zh"]))
    font.setWeight(QFont.Weight.Normal)
    # Unhinted outlines keep CJK stem widths proportional at 200% scaling;
    # default hinting snaps some strokes and makes them look uneven.
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    app.setFont(font)
    return font


def title_font():
    font = QFont(QApplication.instance().font())
    font.setWeight(QFont.Weight.Normal)
    if font.pointSizeF() > 0:
        font.setPointSizeF(font.pointSizeF() + TITLE_POINT_DELTA)
    elif font.pixelSize() > 0:
        font.setPixelSize(int(round(font.pixelSize() * 1.15)))
    return font


def app_icon_path():
    return panel.BUNDLE_DIR / "src" / "gui" / "assets" / "app-icon.ico"


def apply_qt_translator():
    """Load Qt's own translations for standard dialog buttons."""
    global _QT_TRANSLATOR
    app = QApplication.instance()
    if app is None:
        return
    if _QT_TRANSLATOR is not None:
        app.removeTranslator(_QT_TRANSLATOR)
        _QT_TRANSLATOR = None
    if get_language() != "zh":
        return
    candidates = [
        panel.BUNDLE_DIR / "translations" / "qtbase_zh_CN.qm",
    ]
    if not getattr(sys, "frozen", False):
        candidates.append(
            Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))
            / "qtbase_zh_CN.qm")
    for path in candidates:
        if not path.exists():
            continue
        translator = QTranslator(app)
        if translator.load(str(path)):
            app.installTranslator(translator)
            _QT_TRANSLATOR = translator
            break


class QtRunner(panel.Runner):
    """The Tk adapter's shutdown joins for three seconds. Qt polls instead."""

    def request_stop(self):
        self._runtime.request_stop()

    def writer_alive(self):
        # Runtime can return before a timed-out HID writer finishes cleanup.
        driver = getattr(self._runtime, "_driver", None)
        writer = getattr(driver, "_thread", None)
        return writer is not None and writer.is_alive()


class TuningEdit(QLineEdit):
    """Numeric field with the Tk entry's Return/Escape/select-all behavior."""

    commit_requested = Signal()
    cancel_requested = Signal()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.commit_requested.emit()
            event.accept()
            return
        if event.key() == Qt.Key.Key_Escape:
            self.cancel_requested.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        QTimer.singleShot(0, self.selectAll)


class Panel(QWidget):
    log_message = Signal(str)
    proxy_finished = Signal(object)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("ACC Trigger Haptics")
        self.setMinimumWidth(440)
        self.close_deadline = None
        self.close_failed = False
        self._closing_done = False
        self._logger = None
        self._log_handler = None
        self._last_line = ""
        self._syncing = False
        self._pending_values = {}
        self._flash_timers = {}
        self._proxy_busy = False
        self._proxy_thread = None
        self._proxy_state_cache = None
        self._proxy_state_at = None
        self._enabled = True
        self._runtime_fault = None
        self._telemetry_error = None
        self._telemetry_gap = False
        self._sticky_error = None
        self._status_transient = None
        self._last_line = ""

        set_language(panel.load_settings().get("language") or system_language())
        apply_panel_font()
        apply_qt_translator()
        icon_path = app_icon_path()
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
        self._setup_logging()
        self.log_message.connect(self._log, Qt.ConnectionType.QueuedConnection)
        self.proxy_finished.connect(
            self._on_proxy_finished, Qt.ConnectionType.QueuedConnection)
        self._build()
        self._load_values()

        self.runner = QtRunner(self.log_message.emit)
        self.runner.set_drive(True)
        self.runner.start()
        self.timer = QTimer(self)
        self.timer.setInterval(200)
        self.timer.timeout.connect(self._tick)
        self._tick()
        self.timer.start()
        self._log(t("log_started", VERSION))
        self._log_proxy_warning()

    # ── logging ───────────────────────────────────────────────────
    def _setup_logging(self):
        self._logger = logging.getLogger("panel")
        self._logger.setLevel(logging.INFO)
        self._logger.propagate = False
        for existing in list(self._logger.handlers):
            if getattr(existing, "_ath_qt_handler", False):
                self._logger.removeHandler(existing)
                existing.close()
        handler = logging.FileHandler(panel.LOG_PATH, encoding="utf-8")
        handler.setFormatter(logging.Formatter(
            "%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S"))
        handler._ath_qt_handler = True
        self._logger.addHandler(handler)
        self._log_handler = handler

    @staticmethod
    def _telemetry_payload(message):
        match = re.match(r"^\[(?:遥测|Telemetry) [^\]]+\]\s*(.*)$", message)
        return match.group(1) if match else None

    def _observe_log(self, message):
        payload = self._telemetry_payload(message)
        if payload is not None:
            if payload == t("tel_open_missing"):
                self._telemetry_gap = False
                self._telemetry_error = None
            elif payload in (t("tel_stale_long"),
                             t("tel_stale_short", 0.5)):
                self._telemetry_gap = True
                self._telemetry_error = None
            elif payload in (t("tel_recovered"), t("tel_connected")):
                self._telemetry_gap = False
                self._telemetry_error = None
            else:
                # Access/open/mapping errors are not ordinary wait states.
                self._telemetry_error = message
            return False
        if payload is None:
            if message.startswith("PadDriver start failed:"):
                detail = message.split(":", 1)[1].strip()
                self._runtime_fault = ("log_runtime_start_fail", (detail,))
                return False
            if message.startswith("Runtime failed:"):
                detail = message.split(":", 1)[1].strip()
                self._runtime_fault = ("log_runtime_failed", (detail,))
                return False
            if message.startswith("Runtime stopped after "):
                self._runtime_fault = ("log_runtime_stopped", ())
                return False
            for prefix in ("Runtime driver cleanup failed:",
                           "Runtime telemetry cleanup failed:",
                           "Runtime final zero failed:"):
                if message.startswith(prefix):
                    self._sticky_error = (None, (message,))
                    return False
        if message in (t("log_started", VERSION), t("log_exit"),
                       t("log_drive_enabled"), t("log_drive_disabled"),
                       t("log_proxy_missing"), t("log_proxy_unknown_warn")):
            return False
        return True

    def _error_text(self):
        if self._runtime_fault is not None:
            key, args = self._runtime_fault
            return t(key, *args) if key else str(args[0])
        if self._telemetry_error:
            return self._telemetry_error
        if self._sticky_error is not None:
            key, args = self._sticky_error
            return t(key, *args) if key else str(args[0])
        return None

    def _state_status_text(self):
        if self._runtime_fault is not None:
            return t("status_haptics_error")
        if not self._enabled:
            return t("status_haptics_off")
        if not self.runner.is_alive():
            return t("status_haptics_error")
        state = self.runner.state()
        if not state.get("pad"):
            return t("status_wait_pad")
        if not state.get("acc"):
            return t("status_wait_acc")
        if state.get("driving"):
            return t("status_haptics_running")
        return t("status_haptics_on")

    def _render_status(self):
        if not hasattr(self, "status_label"):
            return
        error = self._error_text()
        if error is not None:
            text = error
        elif (self._status_transient is not None
              and monotonic() < self._status_transient[1]):
            text = self._status_transient[0]
        else:
            self._status_transient = None
            text = self._state_status_text()
        if len(text) > 100:
            text = text[:99] + "…"
        self._last_line = text
        self.status_label.setText(text)

    @Slot(str)
    def _log(self, message):
        full_text = str(message)
        try:
            self._logger.info("%s", full_text)
        except Exception:
            pass
        transient = self._observe_log(full_text)
        if transient:
            text = full_text
            if len(text) > 100:
                text = text[:99] + "…"
            self._status_transient = (
                text, monotonic() + TRANSIENT_STATUS_SECONDS)
        self._render_status()

    def _close_logging(self):
        if self._logger is not None and self._log_handler is not None:
            self._logger.removeHandler(self._log_handler)
            self._log_handler.close()
            self._log_handler = None

    # ── layout ────────────────────────────────────────────────────
    def _section_title(self, text):
        label = QLabel(text)
        label.setFont(title_font())
        return label

    def _divider(self):
        divider = QFrame()
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setFrameShadow(QFrame.Shadow.Sunken)
        return divider

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(8)

        # Status: four existing lamps, compact rows.
        self.status_title = self._section_title(t("group_status"))
        layout.addWidget(self.status_title)
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(2)
        layout.addLayout(grid)
        self.indicators = {}
        for row, key in enumerate(("proxy", "pad", "acc", "drive")):
            name, symbol, value = QLabel(), QLabel(), QLabel()
            name.setMinimumHeight(26)
            symbol.setAlignment(Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(name, row, 0)
            grid.addWidget(symbol, row, 1)
            grid.addWidget(value, row, 2)
            self.indicators[key] = name, symbol, value
        grid.setColumnStretch(0, 1)

        layout.addWidget(self._divider())

        # Actions: install/restore only; haptics auto-enable and keep the switch.
        actions = QGridLayout()
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setHorizontalSpacing(8)
        actions.setVerticalSpacing(8)
        self.install_button = QPushButton(t("btn_install"))
        self.install_button.clicked.connect(self._install)
        actions.addWidget(self.install_button, 0, 0)
        self.restore_button = QPushButton(t("btn_restore"))
        self.restore_button.clicked.connect(self._restore)
        actions.addWidget(self.restore_button, 0, 1)
        actions.setColumnStretch(0, 1)
        actions.setColumnStretch(1, 1)
        layout.addLayout(actions)

        # Tuning: section title with the temporary enable switch on the right.
        tuning_header = QHBoxLayout()
        tuning_header.setContentsMargins(0, 0, 0, 0)
        tuning_header.setSpacing(8)
        self.tuning_title = self._section_title(t("qt_group_tuning"))
        tuning_header.addWidget(self.tuning_title)
        tuning_header.addStretch(1)
        self.enable_check = QCheckBox(t("qt_enable_haptics"))
        self.enable_check.setChecked(True)
        self.enable_check.toggled.connect(self._on_enable_toggled)
        tuning_header.addWidget(self.enable_check)
        layout.addLayout(tuning_header)
        tuning = QGridLayout()
        tuning.setContentsMargins(0, 0, 0, 0)
        tuning.setHorizontalSpacing(8)
        tuning.setVerticalSpacing(4)
        layout.addLayout(tuning)
        self.param_labels = {}
        self.min_labels = {}
        self.max_labels = {}
        self.suffix_labels = {}
        self.sliders = {}
        self.edits = {}
        low_role = QPalette.ColorRole.PlaceholderText
        tuning_tip = t("qt_tuning_tooltip")
        self.tuning_title.setToolTip(tuning_tip)
        self.enable_check.setToolTip(tuning_tip)
        for row, key in enumerate(PARAM_KEYS):
            low, high = TUNING_RANGES[key]
            name_label = QLabel(t(panel.LABEL_KEYS[key]))
            name_label.setMinimumWidth(96)
            name_label.setToolTip(tuning_tip)
            self.param_labels[key] = name_label
            tuning.addWidget(name_label, row, 0)

            min_label = QLabel("0")
            min_label.setAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            min_label.setForegroundRole(low_role)
            min_label.setMinimumWidth(12)
            self.min_labels[key] = min_label
            tuning.addWidget(min_label, row, 1)

            slider = QSlider(Qt.Orientation.Horizontal)
            span = panel.SLIDER_SPAN if key in panel.GAIN_KEYS else high
            slider.setRange(0, int(round(span * SLIDER_SCALE)))
            slider.setSingleStep(10)
            slider.setPageStep(100)
            slider.setMinimumWidth(150)
            slider.setToolTip(tuning_tip)
            self.sliders[key] = slider
            tuning.addWidget(slider, row, 2)

            max_label = QLabel(panel.format_value(key, high))
            max_label.setAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            max_label.setForegroundRole(low_role)
            max_label.setMinimumWidth(46)
            self.max_labels[key] = max_label
            tuning.addWidget(max_label, row, 3)

            edit = TuningEdit()
            edit.setToolTip(tuning_tip)
            edit.setAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            edit.setFixedWidth(64)
            edit.commit_requested.connect(
                lambda k=key: self._commit_entry(k))
            edit.editingFinished.connect(
                lambda k=key: self._commit_entry(k))
            edit.cancel_requested.connect(
                lambda k=key: self._cancel_entry(k))
            self.edits[key] = edit
            tuning.addWidget(edit, row, 4)

            suffix = QLabel("×" if key in panel.GAIN_KEYS else "")
            suffix.setForegroundRole(low_role)
            suffix.setToolTip(tuning_tip)
            suffix.setMinimumWidth(12)
            self.suffix_labels[key] = suffix
            tuning.addWidget(suffix, row, 5)

            flash_timer = QTimer(self)
            flash_timer.setSingleShot(True)
            flash_timer.setInterval(1800)
            flash_timer.timeout.connect(lambda k=key: self._clear_flash(k))
            self._flash_timers[key] = flash_timer
        tuning.setColumnStretch(2, 1)
        self._write_timer = QTimer(self)
        self._write_timer.setSingleShot(True)
        self._write_timer.setInterval(250)
        self._write_timer.timeout.connect(self._flush_values)

        layout.addWidget(self._divider())

        # Status message and auxiliary row.
        self.close_error = QLabel()
        self.close_error.setWordWrap(True)
        self.close_error.hide()
        layout.addWidget(self.close_error)
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        self.status_label.setMinimumHeight(34)
        self.status_label.setForegroundRole(low_role)
        layout.addWidget(self.status_label)

        bottom = QHBoxLayout()
        bottom.setContentsMargins(0, 0, 0, 0)
        bottom.setSpacing(8)
        self.lang_box = QComboBox()
        self.lang_box.addItem(t("lang_zh"), "zh")
        self.lang_box.addItem(t("lang_en"), "en")
        self.lang_box.setCurrentIndex(
            max(0, self.lang_box.findData(get_language())))
        self.lang_box.currentIndexChanged.connect(self._on_language)
        bottom.addWidget(self.lang_box)
        bottom.addStretch(1)
        self.log_label = QLabel(t("log_file_label", panel.LOG_PATH.name))
        self.log_label.setForegroundRole(low_role)
        self.log_label.setToolTip(str(panel.LOG_PATH))
        bottom.addWidget(self.log_label)
        bottom.addSpacing(8)
        self.version_label = QLabel("v%s" % VERSION)
        self.version_label.setForegroundRole(low_role)
        bottom.addWidget(self.version_label)
        layout.addLayout(bottom)

    def _load_values(self):
        tuning = panel.load_tuning(panel.config_path())
        for key in PARAM_KEYS:
            value = float(tuning[key])
            position = panel.value_to_position(key, value)
            self._syncing = True
            try:
                self.sliders[key].setValue(round(position * SLIDER_SCALE))
            finally:
                self._syncing = False
            self._show_value(key)
            self.sliders[key].valueChanged.connect(
                lambda _value, k=key: self._on_slide(k))

    # ── tuning ────────────────────────────────────────────────────
    def _current_value(self, key):
        position = self.sliders[key].value() / SLIDER_SCALE
        return panel.position_to_value(key, position)

    def _show_value(self, key):
        self.edits[key].setText("%.2f" % self._current_value(key))

    def _on_slide(self, key):
        if self._syncing:
            return
        self._show_value(key)
        self._clear_flash(key)
        self._pending_values[key] = round(self._current_value(key), 2)
        self._write_timer.start()

    def _cancel_entry(self, key):
        self._show_value(key)
        self._clear_flash(key)

    def _commit_entry(self, key):
        label = t(panel.LABEL_KEYS[key])
        raw = self.edits[key].text().strip()
        text = raw.replace("×", "").replace("x", "").replace("X", "")
        text = text.replace(",", ".").strip()
        current = self._current_value(key)
        if text == "%.2f" % current:
            self._show_value(key)
            return
        try:
            value = float(text)
            if not math.isfinite(value):
                raise ValueError
        except (TypeError, ValueError):
            self._show_value(key)
            self._flash_entry(key, "error")
            self._log(t("log_value_bad", label))
            return

        low, high = TUNING_RANGES[key]
        clamped = max(low, min(high, value))
        position = panel.value_to_position(key, clamped)
        self._syncing = True
        try:
            self.sliders[key].setValue(round(position * SLIDER_SCALE))
        finally:
            self._syncing = False
        self._show_value(key)
        self._pending_values[key] = round(clamped, 2)
        if not self._flush_values():
            return

        if clamped != value:
            self._flash_entry(key, "warning")
            if value > high:
                self._log(t("log_value_max", label,
                            panel.format_value(key, high)))
            else:
                self._log(t("log_value_min", label))
        else:
            self._clear_flash(key)

    def _flash_color(self, kind):
        dark = self.palette().color(QPalette.ColorRole.Window).lightness() < 128
        if kind == "error":
            return QColor("#ff7b72" if dark else "#c62828")
        return QColor("#ffb74d" if dark else "#b26a00")

    def _flash_entry(self, key, kind):
        timer = self._flash_timers.get(key)
        if timer is not None:
            timer.stop()
        palette = QPalette(self.edits[key].palette())
        palette.setColor(QPalette.ColorRole.Text, self._flash_color(kind))
        self.edits[key].setPalette(palette)
        if timer is not None:
            timer.start()

    def _clear_flash(self, key):
        timer = self._flash_timers.get(key)
        if timer is not None:
            timer.stop()
        self.edits[key].setPalette(QPalette())

    def _flush_values(self):
        if self._write_timer.isActive():
            self._write_timer.stop()
        if not self._pending_values:
            return True
        try:
            panel.save_values(panel.config_path(), self._pending_values)
        except Exception as exc:
            self._sticky_error = ("log_save_fail", (str(exc),))
            self._log(t("log_save_fail", exc))
            return False
        self._sticky_error = None
        summary = " | ".join(
            "%s %s" % (t(panel.LABEL_KEYS[key]),
                       panel.format_value(key, value))
            for key, value in self._pending_values.items())
        self._pending_values.clear()
        self._log(t("log_saved", summary))
        return True

    # ── language ──────────────────────────────────────────────────
    def _refresh_texts(self):
        self.status_title.setFont(title_font())
        self.tuning_title.setFont(title_font())
        self.status_title.setText(t("group_status"))
        self.tuning_title.setText(t("qt_group_tuning"))
        tip = t("qt_tuning_tooltip")
        self.tuning_title.setToolTip(tip)
        self.enable_check.setText(t("qt_enable_haptics"))
        self.enable_check.setToolTip(tip)
        for key in PARAM_KEYS:
            self.param_labels[key].setText(t(panel.LABEL_KEYS[key]))
            self.param_labels[key].setToolTip(tip)
            self.sliders[key].setToolTip(tip)
            self.edits[key].setToolTip(tip)
            self.suffix_labels[key].setToolTip(tip)
        self.install_button.setText(t("btn_install"))
        self.restore_button.setText(t("btn_restore"))
        self.lang_box.setItemText(0, t("lang_zh"))
        self.lang_box.setItemText(1, t("lang_en"))
        self.log_label.setText(t("log_file_label", panel.LOG_PATH.name))
        self.log_label.setToolTip(str(panel.LOG_PATH))
        if self.close_failed:
            self.close_error.setText(t("close_timeout"))
        if self.close_deadline is None:
            self._tick()
        else:
            self._refresh_indicators()
            self._render_status()

    def _on_language(self, _index=None):
        code = self.lang_box.currentData()
        if code == get_language():
            return
        self._flush_values()
        set_language(code)
        apply_panel_font(code)
        apply_qt_translator()
        settings = panel.load_settings()
        settings["language"] = code
        panel.save_settings(settings)
        for timer in self._flash_timers.values():
            timer.stop()
        for key in PARAM_KEYS:
            self._clear_flash(key)
        self._refresh_texts()
        self._log(t("log_language", "English" if code == "en" else "中文"))

    # ── proxy actions (background worker) ─────────────────────────
    def _proxy_dialog(self, kind, title_key, body_key=None,
                      body_args=(), body_text=None):
        return {"kind": kind, "title_key": title_key, "body_key": body_key,
                "body_args": tuple(body_args), "body_text": body_text}

    def _error_dialog_from_proxy(self, exc):
        return self._proxy_dialog(
            "critical", exc.title_key, exc.body_key, exc.body_args)

    def _proxy_work(self, action):
        folder = panel.acc_bin()
        if folder is None:
            return {
                "dialog": self._proxy_dialog(
                    "critical", "dlg_no_acc_title", "dlg_no_acc_short"),
                "logs": [], "refresh": False,
            }
        if panel.acc_running():
            return {
                "dialog": self._proxy_dialog(
                    "warning", "dlg_running_title", "dlg_running_body"),
                "logs": [], "refresh": False,
            }
        if action == "install":
            if not panel.PROXY_SOURCE.exists() and not panel.PROXY_LOCAL.exists():
                return {
                    "dialog": self._proxy_dialog(
                        "critical", "dlg_missing_title", "dlg_missing_body"),
                    "logs": [], "refresh": False,
                }
            source = (panel.PROXY_SOURCE if panel.PROXY_SOURCE.exists()
                      else panel.PROXY_LOCAL)
            try:
                result = panel.install_proxy(folder, source)
            except panel.ProxyError as exc:
                return {"dialog": self._error_dialog_from_proxy(exc),
                        "logs": [], "refresh": False}
            except PermissionError:
                return {
                    "dialog": self._proxy_dialog(
                        "critical", "dlg_denied_title", "dlg_denied_body"),
                    "logs": [], "refresh": False,
                }
            except Exception as exc:
                return {
                    "dialog": self._proxy_dialog(
                        "critical", "dlg_copy_fail_title", body_text=str(exc)),
                    "logs": [], "refresh": False,
                }
            logs = []
            if result.get("backup_preserved"):
                logs.append(("log_backup_preserved",
                             (str(Path(folder) / panel.PROXY_BACKUP),)))
            logs.append(("log_installed", ()))
            return {"dialog": None, "logs": logs, "refresh": True}

        try:
            result = panel.restore_proxy(folder)
        except panel.ProxyError as exc:
            return {"dialog": self._error_dialog_from_proxy(exc),
                    "logs": [], "refresh": False}
        except Exception as exc:
            return {
                "dialog": self._proxy_dialog(
                    "critical", "dlg_restore_fail_title", body_text=str(exc)),
                "logs": [], "refresh": False,
            }
        restored = result.get("action")
        if restored == "nothing":
            return {"dialog": None,
                    "logs": [("log_nothing_to_restore", ())], "refresh": True}
        if restored == "moved":
            logs = [("log_restored_moved",
                     (result["target"], result["kept_backup"]))]
            dialog = self._proxy_dialog(
                "information", "dlg_backup_kept_title",
                "dlg_backup_kept_body",
                (result["target"], result["kept_backup"]))
            return {"dialog": dialog, "logs": logs, "refresh": True}
        return {"dialog": None, "logs": [("log_restored", ())],
                "refresh": True}

    def _start_proxy_action(self, action):
        if self._proxy_busy or self._closing_done:
            return
        if self.close_deadline is not None or self.close_failed:
            return
        self._proxy_busy = True
        self.install_button.setEnabled(False)
        self.restore_button.setEnabled(False)
        worker = threading.Thread(
            target=self._proxy_worker, args=(action,),
            name="proxy-" + action, daemon=True)
        self._proxy_thread = worker
        worker.start()

    def _proxy_worker(self, action):
        try:
            result = self._proxy_work(action)
        except Exception as exc:
            result = {
                "dialog": self._proxy_dialog(
                    "critical", "dlg_restore_fail_title"
                    if action == "restore" else "dlg_copy_fail_title",
                    body_text=str(exc)),
                "logs": [], "refresh": False,
            }
        self.proxy_finished.emit(result)

    def _install(self):
        self._start_proxy_action("install")

    def _restore(self):
        self._start_proxy_action("restore")

    def _proxy_alive(self):
        worker = self._proxy_thread
        return self._proxy_busy or (worker is not None and worker.is_alive())

    @Slot(object)
    def _on_proxy_finished(self, result):
        self._proxy_busy = False
        self._proxy_thread = None
        self._invalidate_proxy_cache()
        for key, args in result.get("logs", ()):
            self._log(t(key, *args))
        if result.get("refresh"):
            if self.close_deadline is None:
                self._tick()
            else:
                self._refresh_indicators()
        dialog = result.get("dialog")
        if dialog and self.close_deadline is None and not self.close_failed:
            title = t(dialog["title_key"])
            if dialog.get("body_key") is not None:
                body = t(dialog["body_key"], *dialog.get("body_args", ()))
            else:
                body = dialog.get("body_text") or ""
            kind = dialog["kind"]
            if kind == "warning":
                QMessageBox.warning(self, title, body)
            elif kind == "information":
                QMessageBox.information(self, title, body)
            else:
                QMessageBox.critical(self, title, body)
        self._refresh_action_buttons()

    # ── runtime switch and indicators ─────────────────────────────
    def _log_proxy_warning(self, force=False):
        kind = self._proxy_state(force=force)
        if kind == "unknown":
            self._log(t("log_proxy_unknown_warn"))
        elif kind != "ours":
            self._log(t("log_proxy_missing"))

    def _on_enable_toggled(self, checked):
        if self.close_deadline is not None or self.close_failed:
            return
        self._set_enabled(bool(checked), user=True)

    def _set_enabled(self, enabled, *, user=False):
        if self.close_deadline is not None or self.close_failed:
            return
        self._enabled = bool(enabled)
        if not self._enabled:
            if (self._runtime_fault is not None
                    and self._runtime_fault[0] == "log_runtime_start_fail"
                    and self.runner.is_alive()):
                self._runtime_fault = None
            if user:
                self._log(t("log_drive_disabled"))
            self.runner.set_drive(False)
        else:
            if self._runtime_fault is not None:
                self._runtime_fault = None
            if user:
                self._log_proxy_warning(force=True)
                self._log(t("log_drive_enabled"))
            if not self.runner.is_alive():
                if self.runner.writer_alive() or self._proxy_alive():
                    self._render_status()
                    return
                if user:
                    self._log(t("log_starting"))
                runner = QtRunner(self.log_message.emit)
                self.runner = runner
                runner.set_drive(True)
                runner.start()
            else:
                self.runner.set_drive(True)
        self._render_status()

    def _indicator(self, key, state):
        name, symbol, value = self.indicators[key]
        text = t(f"lamp_{key}_{state}").replace("：", ":", 1)
        caption, _, status = text.partition(":")
        name.setText(caption)
        value.setText(status.strip())
        value.setAccessibleName(text)
        symbol.setText(
            {"on": "●", "unknown": "?", "error": "?"}.get(state, "○"))
        role = QPalette.ColorRole
        symbol.setForegroundRole(role.Accent if state == "on" else role.WindowText)

    def _proxy_state(self, force=False):
        now = monotonic()
        if (not force and self._proxy_state_cache is not None
                and self._proxy_state_at is not None
                and now - self._proxy_state_at < PROXY_CACHE_SECONDS):
            return self._proxy_state_cache[0]
        state, path = panel.proxy_state()
        self._proxy_state_cache = (state, path)
        self._proxy_state_at = now
        return state

    def _invalidate_proxy_cache(self):
        self._proxy_state_cache = None
        self._proxy_state_at = None

    def _drive_state(self, state, alive):
        if self._runtime_fault is not None or not alive:
            return "error"
        if not self._enabled:
            return "disabled"
        if state.get("driving") and state.get("pad") and state.get("acc"):
            return "on"
        return "standby"

    def _refresh_indicators(self):
        state = self.runner.state()
        alive = self.runner.is_alive()
        if state.get("acc"):
            self._telemetry_gap = False
            self._telemetry_error = None
        proxy = self._proxy_state()
        self._indicator(
            "proxy", {"ours": "on", "unknown": "unknown"}.get(proxy, "off"))
        if state.get("pad"):
            self._indicator("pad", "on")
        else:
            self._indicator("pad", "wait" if alive else "off")
        if state.get("acc"):
            self._indicator("acc", "on")
        elif self._telemetry_gap:
            self._indicator("acc", "gap")
        else:
            self._indicator("acc", "wait")
        self._indicator("drive", self._drive_state(state, alive))
        return state

    def _refresh_action_buttons(self):
        available = not self.close_failed and self.close_deadline is None
        if available and not self.runner.is_alive():
            available = not self.runner.writer_alive()
        self.enable_check.setEnabled(available)
        proxy_available = available and not self._proxy_busy
        self.install_button.setEnabled(proxy_available)
        self.restore_button.setEnabled(proxy_available)

    def _tick(self):
        if self.close_deadline is not None:
            if (not self.runner.is_alive() and not self.runner.writer_alive()
                    and not self._proxy_alive()):
                self.close()
            elif monotonic() >= self.close_deadline:
                self.close_deadline = None
                self.close_failed = True
                self.close_error.setText(t("close_timeout"))
                self.close_error.show()
                self.adjustSize()
                self._refresh_action_buttons()
            return
        if (not self._closing_done and self._runtime_fault is None
                and not self.runner.is_alive()):
            self._runtime_fault = ("status_haptics_error", ())
        self._refresh_indicators()
        self._refresh_action_buttons()
        self._render_status()

    # ── close ─────────────────────────────────────────────────────
    def _finish_close(self, event):
        if self._closing_done:
            event.accept()
            return
        self._closing_done = True
        self._flush_values()
        self._log(t("log_exit"))
        self._close_logging()
        self.timer.stop()
        event.accept()

    def closeEvent(self, event):
        if (not self.runner.is_alive() and not self.runner.writer_alive()
                and not self._proxy_alive()):
            self._finish_close(event)
            return
        event.ignore()
        if self.close_deadline is None:
            self.close_error.hide()
            self.close_deadline = monotonic() + 3.0
            self._flush_values()
            for button in (self.enable_check, self.install_button,
                           self.restore_button):
                button.setEnabled(False)
            self.runner.set_drive(False)
            self.runner.request_stop()


def main():
    app = QApplication(sys.argv)
    if app.setStyle("windows11") is None:
        raise RuntimeError("The Qt windows11 style is required.")
    icon_path = app_icon_path()
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    window = Panel()
    window.adjustSize()
    window.show()
    frame = window.frameGeometry()
    frame.moveCenter(window.screen().availableGeometry().center())
    window.move(frame.topLeft())
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
