# -*- coding: utf-8 -*-
"""Synchronous coordinator for telemetry, haptics and pad output."""

import threading
import time
import math

from acc_telemetry import AccTelemetry
from haptics_engine import HapticsEngine, config_path, load_tuning_result
from pad_driver import PadDriver

ZERO_ACK_TIMEOUT = 1.0
RECOVERABLE_LIMIT = 3


class FatalRuntimeError(RuntimeError):
    pass


def _mtime(path):
    try:
        return path.stat().st_mtime
    except OSError:
        return None


class Runtime:
    """Runs the application loop on its caller's thread."""

    def __init__(self, *, hz=60.0, auto_drive=True, log=None):
        self.hz = max(float(hz), 1.0)
        self._auto_drive = bool(auto_drive)
        self._log = log or (lambda _message: None)
        self._guard = threading.RLock()
        self._stop = threading.Event()
        self._drive_wanted = bool(auto_drive)
        self._state = {"acc": False, "pad": False, "driving": False,
                       "message": ""}
        self._last_write_generation = 0
        self._last_writer_generation = 0
        self._driver = None
        self._driver_started = False
        self._telemetry = None
        self._exit_code = 0
        self.time_limit_reached = False

    def state(self):
        with self._guard:
            return dict(self._state)

    def set_drive(self, wanted):
        with self._guard:
            self._drive_wanted = bool(wanted)

    def request_stop(self):
        self._stop.set()

    @staticmethod
    def _snapshot(driver):
        return driver.status()

    def _check_driver_fault(self, driver):
        state = self._snapshot(driver)
        write_generation = state.get("write_error_generation", 0)
        writer_generation = state.get("writer_error_generation", 0)
        if write_generation != self._last_write_generation:
            self._last_write_generation = write_generation
            raise FatalRuntimeError("HID write failed: %s" % state.get("last_error"))
        if writer_generation != self._last_writer_generation:
            self._last_writer_generation = writer_generation
            raise FatalRuntimeError("Pad writer failed: %s" % state.get("last_error"))
        return state

    @staticmethod
    def _zero(driver):
        request_id = driver.request_zero()
        if not driver.wait_zero_ack(request_id, ZERO_ACK_TIMEOUT):
            raise FatalRuntimeError("HID zero write was not acknowledged")

    def _recover_frame_error(self, exc, driver, engine, connected):
        # No output could have reached the device while disconnected. When a
        # device is connected, recovery must obtain a fresh zero-write ack.
        if connected:
            self._zero(driver)
        engine.reset()
        self._log("Recoverable frame error: %s" % exc)

    def run(self, *, max_seconds=0.0, on_frame=None):
        started = time.monotonic()
        interval = 1.0 / self.hz
        next_tick = started
        have_signal = False
        failures = 0
        tuning_file = config_path()
        config_mtime = _mtime(tuning_file)
        last_config_check = 0.0
        reload_failed = False
        fatal_driver_fault = False
        engine = None
        try:
            ok, tuning = load_tuning_result(tuning_file, fallback=None,
                                            report=self._log)
            reload_failed = not ok
            engine = HapticsEngine(tuning)
            self._telemetry = AccTelemetry(log=self._log)
            driver = PadDriver(log=self._log)
            self._driver = driver
            if self._auto_drive:
                initial = self._snapshot(driver)
                self._last_write_generation = initial.get("write_error_generation", 0)
                self._last_writer_generation = initial.get("writer_error_generation", 0)
                driver.start()
                self._driver_started = True

            while not self._stop.is_set():
                now = time.monotonic()
                if max_seconds and now - started >= max_seconds:
                    self.time_limit_reached = True
                    break

                state = self._check_driver_fault(driver)
                with self._guard:
                    wanted = self._drive_wanted
                    driving = self._state["driving"]

                if wanted and not driving:
                    if not self._driver_started:
                        try:
                            initial = self._snapshot(driver)
                            self._last_write_generation = initial.get(
                                "write_error_generation", 0)
                            self._last_writer_generation = initial.get(
                                "writer_error_generation", 0)
                            driver.start()
                            self._driver_started = True
                        except Exception as exc:
                            self._log("PadDriver start failed: %s" % exc)
                            if self._auto_drive:
                                raise
                            with self._guard:
                                self._drive_wanted = False
                            wanted = False
                    if wanted:
                        with self._guard:
                            self._state["driving"] = True
                        driving = True

                if not wanted and driving:
                    # Always clear the PadDriver target, even when disconnected:
                    # an automatic reconnect must not replay an old non-zero
                    # target after the user pressed Stop. Only a connected driver
                    # can produce a zero ACK.
                    driver.set_vibration(0.0, 0.0, 0.0, 0.0)
                    state = self._snapshot(driver)
                    if state.get("connected"):
                        try:
                            self._zero(driver)
                        except FatalRuntimeError:
                            # The device may have disappeared while the zero was
                            # pending. The target is already zero, so a later
                            # reconnect is safe; only re-raise if still connected.
                            if self._snapshot(driver).get("connected"):
                                raise
                    engine.reset()
                    have_signal = False
                    with self._guard:
                        self._state["driving"] = False
                    driving = False

                try:
                    snap = self._telemetry.latest()
                except Exception as exc:
                    try:
                        self._recover_frame_error(exc, driver, engine,
                                                  bool(state.get("connected")))
                    except FatalRuntimeError:
                        raise
                    failures += 1
                    have_signal = False
                    snap = None
                    if failures >= RECOVERABLE_LIMIT:
                        self._log("Runtime stopped after %d consecutive recoverable errors"
                                   % failures)
                        self._exit_code = 1
                        break

                motors = None
                complete_frame = False
                if wanted and driving:
                    if snap is None:
                        if have_signal:
                            self._zero(driver)
                            engine.reset()
                            have_signal = False
                    elif state.get("connected"):
                        try:
                            motors = engine.update(snap, now=now)
                        except Exception as exc:
                            try:
                                self._recover_frame_error(exc, driver, engine, True)
                            except FatalRuntimeError:
                                raise
                            failures += 1
                            have_signal = False
                            if failures >= RECOVERABLE_LIMIT:
                                self._log("Runtime stopped after %d consecutive recoverable errors"
                                           % failures)
                                self._exit_code = 1
                                break
                        else:
                            # Output submission and acknowledgement are outside
                            # the recoverable calculation-error boundary.
                            output_generation = driver.set_vibration(*motors)
                            if not driver.wait_write_ack(output_generation,
                                                         ZERO_ACK_TIMEOUT):
                                self._check_driver_fault(driver)
                                raise FatalRuntimeError(
                                    "HID output target was not acknowledged")
                            state = self._check_driver_fault(driver)
                            complete_frame = True
                            have_signal = True

                if complete_frame:
                    failures = 0
                    if on_frame:
                        try:
                            on_frame(snap, motors, engine)
                        except Exception as exc:
                            self._log("Status callback failed: %s" % exc)

                now = time.monotonic()
                if now - last_config_check >= 1.0:
                    last_config_check = now
                    mtime = _mtime(tuning_file)
                    if reload_failed or mtime != config_mtime:
                        okay, updated = load_tuning_result(
                            tuning_file, fallback=engine.tuning, report=self._log)
                        if okay:
                            engine.set_tuning(updated)
                            config_mtime = mtime
                            reload_failed = False
                        else:
                            reload_failed = True

                state = self._snapshot(driver)
                with self._guard:
                    self._state.update(acc=snap is not None,
                                       pad=state.get("connected", False))
                next_tick += interval
                delay = next_tick - time.monotonic()
                if delay > 0:
                    self._stop.wait(delay)
                else:
                    next_tick = time.monotonic()
        except KeyboardInterrupt:
            pass
        except Exception as exc:
            if isinstance(exc, FatalRuntimeError):
                fatal_driver_fault = True
            self._log("Runtime failed: %s: %s" % (type(exc).__name__, exc))
            self._exit_code = 1
        finally:
            driver = self._driver
            if driver is not None:
                if self._driver_started and not fatal_driver_fault:
                    try:
                        state = self._snapshot(driver)
                        if state.get("connected") and have_signal:
                            self._zero(driver)
                    except Exception as exc:
                        self._log("Runtime final zero failed: %s" % exc)
                        self._exit_code = 1
                        fatal_driver_fault = True
                try:
                    if fatal_driver_fault:
                        stopped = driver.disable_reconnect()
                    else:
                        stopped = driver.stop()
                    if stopped is False:
                        self._log("Driver writer did not stop before timeout")
                        self._exit_code = 1
                except Exception as exc:
                    self._log("Runtime driver cleanup failed: %s" % exc)
                    self._exit_code = 1
            if self._telemetry is not None:
                try:
                    self._telemetry.close()
                except Exception as exc:
                    self._log("Runtime telemetry cleanup failed: %s" % exc)
                    self._exit_code = 1
            with self._guard:
                self._state.update(acc=False, pad=False, driving=False)
        return self._exit_code

    def run_pad_diagnostic(self, *, channel, strength=10, duration=1.0):
        """Run one bounded, no-ACC output check on exactly one motor channel."""
        def note(message):
            try:
                self._log(message)
            except Exception:
                pass

        channels = {
            "left-grip": (0, 1),
            "right-grip": (1, 1),
            "left-trigger": (2, 1),
            "right-trigger": (3, 1),
        }
        if channel not in channels:
            raise ValueError("channel must be one of: %s" % ", ".join(channels))
        if isinstance(strength, bool) or not isinstance(strength, int) \
                or not 1 <= strength <= 20:
            raise ValueError("strength must be an integer from 1 to 20 percent")
        if isinstance(duration, bool) or not isinstance(duration, (int, float)) \
                or not math.isfinite(duration) \
                or not 0.2 <= duration <= 2.0:
            raise ValueError("duration must be from 0.2 to 2.0 seconds")

        driver = PadDriver(log=self._log)
        self._driver = driver
        exit_code = 0
        levels = [0.0, 0.0, 0.0, 0.0]
        index, _ = channels[channel]
        levels[index] = strength / 100.0
        try:
            driver.start()
            self._driver_started = True
            generation = driver.set_vibration(*levels)
            if not driver.wait_write_ack(generation, ZERO_ACK_TIMEOUT):
                self._check_driver_fault(driver)
                raise FatalRuntimeError("HID diagnostic target was not acknowledged")
            self._check_driver_fault(driver)
            time.sleep(float(duration))
        except KeyboardInterrupt:
            note("Pad diagnostic interrupted")
            exit_code = 130
        except Exception as exc:
            note("Pad diagnostic failed: %s: %s" % (type(exc).__name__, exc))
            exit_code = 1
        finally:
            try:
                self._zero(driver)
            except BaseException as exc:
                note("Pad diagnostic zero failed: %s" % exc)
                exit_code = 1
            try:
                stopped = driver.stop()
                if stopped is False:
                    note("Pad diagnostic writer did not stop before timeout")
                    exit_code = 1
            except BaseException as exc:
                note("Pad diagnostic driver cleanup failed: %s" % exc)
                exit_code = 1
            finally:
                self._driver = None
                self._driver_started = False
                with self._guard:
                    self._state.update(acc=False, pad=False, driving=False)
        self._exit_code = exit_code
        return exit_code
