"""Offline Runtime coordination tests using small fakes."""

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import runtime
import main


class FakeTelemetry:
    def __init__(self, values=None, after_latest=None, log=None):
        self.values = list(values or [object()])
        self.calls = 0
        self.after_latest = after_latest
        self.closed = False

    def latest(self):
        self.calls += 1
        if self.after_latest:
            self.after_latest(self.calls)
        value = self.values.pop(0) if self.values else object()
        if isinstance(value, BaseException):
            raise value
        return value

    def close(self):
        self.closed = True


class FakeEngine:
    def __init__(self, tuning):
        self.tuning = tuning
        self.resets = 0
        self.updates = 0
        self.fail_updates = 0

    def update(self, snap, now=None):
        self.updates += 1
        if self.fail_updates:
            self.fail_updates -= 1
            raise ArithmeticError("fake engine failure")
        return (0.2, 0.0, 0.0, 0.0)

    def reset(self):
        self.resets += 1

    def set_tuning(self, tuning):
        self.tuning = tuning


class FakeDriver:
    def __init__(self, log=None):
        self.generation = 0
        self.writer_generation = 0
        self.output = 0
        self.target = (0.0, 0.0, 0.0, 0.0)
        self.zeros = 0
        self.started = False
        self.connected_state = True
        self.last_error = None
        self.failed_output_ack = False
        self.failed_zero_ack = False
        self.raise_output = False
        self.stopped = False
        self.disabled = False

    def start(self):
        self.started = True

    @property
    def connected(self):
        return self.started and self.connected_state

    def status(self):
        return {"connected": self.connected, "write_error_generation": self.generation,
                "writer_error_generation": self.writer_generation,
                "last_error": self.last_error, "last_sent": (20, 0, 0, 0)}

    def set_vibration(self, *values):
        self.output += 1
        self.target = tuple(values)
        if self.raise_output:
            raise OSError("fake output submission failure")
        return self.output

    def wait_write_ack(self, generation, timeout):
        if self.failed_output_ack:
            return False
        return True

    def request_zero(self):
        self.zeros += 1
        return self.zeros

    def wait_zero_ack(self, request_id, timeout):
        return not self.failed_zero_ack

    def disable_reconnect(self):
        self.disabled = True
        return self.stop()

    def stop(self):
        self.stopped = True
        self.started = False
        return True


class RuntimeTests(unittest.TestCase):
    def _run_with_fakes(self, runtime_obj, telemetry=None, driver=None,
                        engine=None, on_frame=None, max_seconds=0.0):
        telemetry = telemetry or FakeTelemetry()
        driver = driver or FakeDriver()
        engine = engine or FakeEngine({})
        patches = (
            mock.patch.object(runtime, "config_path", return_value=Path(tempfile.gettempdir()) / "ath-test-no-config.toml"),
            mock.patch.object(runtime, "load_tuning_result", return_value=(True, {})),
            mock.patch.object(runtime, "AccTelemetry", return_value=telemetry),
            mock.patch.object(runtime, "HapticsEngine", return_value=engine),
            mock.patch.object(runtime, "PadDriver", return_value=driver),
        )
        with patches[0], patches[1], patches[2], patches[3], patches[4]:
            result = runtime_obj.run(on_frame=on_frame, max_seconds=max_seconds)
        return result, telemetry, driver, engine

    def test_complete_frame_runs_and_stops_cleanly(self):
        rt = runtime.Runtime(auto_drive=True)
        code, _telemetry, driver, _engine = self._run_with_fakes(
            rt, on_frame=lambda *_: rt.request_stop())
        self.assertEqual(code, 0)
        self.assertGreaterEqual(driver.output, 1)
        self.assertTrue(driver.stopped)

    def test_missing_output_ack_stops_runtime(self):
        rt = runtime.Runtime(auto_drive=True)
        driver = FakeDriver()
        driver.failed_output_ack = True
        code, _telemetry, driver, _engine = self._run_with_fakes(rt, driver=driver)
        self.assertEqual(code, 1)
        self.assertTrue(driver.disabled)

    def test_write_failure_generation_change_stops_runtime_immediately(self):
        rt = runtime.Runtime(auto_drive=True)
        driver = FakeDriver()
        def fail_after_snapshot(_call):
            driver.generation += 1
            driver.last_error = "fake WriteFile failure"
        telemetry = FakeTelemetry(after_latest=fail_after_snapshot)
        code, _telemetry, driver, _engine = self._run_with_fakes(
            rt, telemetry=telemetry, driver=driver)
        self.assertEqual(code, 1)
        self.assertTrue(driver.disabled)
        self.assertEqual(driver.output, 1)

    def test_unexpected_writer_generation_stops_runtime_immediately(self):
        rt = runtime.Runtime(auto_drive=True)
        driver = FakeDriver()
        def fail_writer(_call):
            driver.writer_generation += 1
            driver.last_error = "unexpected writer failure"
        telemetry = FakeTelemetry(after_latest=fail_writer)
        code, _telemetry, driver, _engine = self._run_with_fakes(
            rt, telemetry=telemetry, driver=driver)
        self.assertEqual(code, 1)
        self.assertTrue(driver.disabled)

    def test_disconnected_driver_keeps_runtime_polling_without_false_write_failure(self):
        rt = runtime.Runtime(hz=200.0, auto_drive=True)
        driver = FakeDriver()
        driver.connected_state = False
        code, telemetry, driver, _engine = self._run_with_fakes(
            rt, driver=driver, max_seconds=0.03)
        self.assertEqual(code, 0)
        self.assertGreater(telemetry.calls, 1)
        self.assertEqual(driver.output, 0)
        self.assertTrue(rt.time_limit_reached)

    def test_cli_preserves_hz_seconds_and_only_reports_elapsed_limit(self):
        class RuntimeStub:
            def __init__(self, **kwargs):
                self.kwargs = kwargs
                self.time_limit_reached = False
                self.run_kwargs = None

            def run(self, **kwargs):
                self.run_kwargs = kwargs
                self.time_limit_reached = self.run_reached
                return 0

        for reached, expect_message in ((False, False), (True, True)):
            runtime_stub = RuntimeStub()
            runtime_stub.run_reached = reached
            output = io.StringIO()
            with mock.patch.object(sys, "argv", ["main.py", "--hz", "48",
                                                  "--seconds", "5", "--status"]), \
                    mock.patch.object(main, "set_language"), \
                    mock.patch.object(main, "system_language", return_value="en"), \
                    mock.patch.object(main, "config_path",
                                      return_value=Path(tempfile.gettempdir()) / "absent-ath-config"), \
                    mock.patch.object(main, "t", side_effect=lambda key, *args: key), \
                    mock.patch.object(main, "Runtime", return_value=runtime_stub) as make_runtime, \
                    contextlib.redirect_stdout(output):
                code = main.main()
            self.assertEqual(code, 0)
            self.assertEqual(make_runtime.call_args.kwargs["hz"], 48.0)
            self.assertTrue(make_runtime.call_args.kwargs["auto_drive"])
            self.assertEqual(runtime_stub.run_kwargs["max_seconds"], 5.0)
            self.assertIsNotNone(runtime_stub.run_kwargs["on_frame"])
            self.assertEqual("cli_selftest_done" in output.getvalue(), expect_message)

    def test_three_consecutive_recoverable_errors_stop(self):
        rt = runtime.Runtime(auto_drive=True)
        telemetry = FakeTelemetry([OSError("read 1"), OSError("read 2"),
                                   OSError("read 3")])
        code, telemetry, driver, engine = self._run_with_fakes(rt, telemetry=telemetry)
        self.assertEqual(code, 1)
        self.assertEqual(telemetry.calls, 3)
        self.assertEqual(engine.resets, 3)
        self.assertEqual(driver.zeros, 3)

    def test_complete_successful_frame_resets_consecutive_error_count(self):
        rt = runtime.Runtime(auto_drive=True)
        telemetry = FakeTelemetry([OSError("read 1"), OSError("read 2"), object(),
                                   OSError("read 3"), OSError("read 4"), object()])
        successful_frames = [0]
        def on_frame(*_):
            successful_frames[0] += 1
            if successful_frames[0] == 2:
                rt.request_stop()
        code, telemetry, _driver, _engine = self._run_with_fakes(
            rt, telemetry=telemetry, on_frame=on_frame)
        self.assertEqual(code, 0)
        self.assertEqual(telemetry.calls, 6)
        self.assertEqual(successful_frames[0], 2)

    def test_engine_errors_are_recoverable_but_output_errors_are_fatal(self):
        rt = runtime.Runtime(auto_drive=True)
        engine = FakeEngine({})
        engine.fail_updates = 3
        code, _telemetry, driver, _engine = self._run_with_fakes(
            rt, engine=engine)
        self.assertEqual(code, 1)
        self.assertEqual(driver.zeros, 3)

        rt = runtime.Runtime(auto_drive=True)
        driver = FakeDriver()
        driver.raise_output = True
        code, _telemetry, driver, _engine = self._run_with_fakes(rt, driver=driver)
        self.assertEqual(code, 1)
        self.assertEqual(driver.zeros, 0)

    def test_zero_ack_failure_is_fatal_and_cleanup_runs(self):
        rt = runtime.Runtime(auto_drive=False)
        rt.set_drive(True)
        driver = FakeDriver()
        driver.failed_zero_ack = True
        telemetry = FakeTelemetry(after_latest=lambda n: rt.set_drive(False) if n == 2 else None)
        code, telemetry, driver, _engine = self._run_with_fakes(
            rt, telemetry=telemetry, driver=driver,
            on_frame=lambda *_: None)
        self.assertEqual(code, 1)
        self.assertTrue(telemetry.closed)
        self.assertTrue(driver.disabled)

    def test_gui_drive_off_waits_for_zero_and_runtime_keeps_polling(self):
        rt = runtime.Runtime(hz=200.0, auto_drive=False)
        rt.set_drive(True)
        frames = [0]
        def after_latest(calls):
            if calls == 3:
                rt.set_drive(True)
        telemetry = FakeTelemetry(after_latest=after_latest)
        def on_frame(*_):
            frames[0] += 1
            if frames[0] == 1:
                rt.set_drive(False)
            elif frames[0] == 2:
                rt.request_stop()
        code, telemetry, driver, _engine = self._run_with_fakes(
            rt, telemetry=telemetry, on_frame=on_frame)
        self.assertEqual(code, 0)
        self.assertGreaterEqual(telemetry.calls, 4)
        self.assertGreaterEqual(driver.zeros, 1)
        self.assertEqual(frames[0], 2)

    def test_gui_stop_without_device_does_not_wait_for_zero_or_exit(self):
        rt = runtime.Runtime(hz=200.0, auto_drive=False)
        rt.set_drive(True)
        driver = FakeDriver()
        driver.connected_state = False
        driver.failed_zero_ack = True
        driver.target = (0.5, 0.0, 0.0, 0.0)
        def after_latest(calls):
            if calls == 1:
                rt.set_drive(False)
        telemetry = FakeTelemetry(after_latest=after_latest)
        code, telemetry, driver, _engine = self._run_with_fakes(
            rt, telemetry=telemetry, driver=driver, max_seconds=0.05)
        self.assertEqual(code, 0)
        self.assertGreaterEqual(telemetry.calls, 2)
        self.assertEqual(driver.zeros, 0)
        self.assertEqual(driver.target, (0.0, 0.0, 0.0, 0.0))
        self.assertFalse(rt.state()["driving"])
        self.assertTrue(rt.time_limit_reached)

    def test_gui_stop_then_start_without_device_keeps_runtime_alive(self):
        rt = runtime.Runtime(hz=200.0, auto_drive=False)
        rt.set_drive(True)
        driver = FakeDriver()
        driver.connected_state = False
        driver.failed_zero_ack = True
        observed = []
        def after_latest(calls):
            if calls == 1:
                rt.set_drive(False)
            elif calls == 3:
                rt.set_drive(True)
            elif calls == 5:
                observed.append(rt.state()["driving"])
        telemetry = FakeTelemetry(after_latest=after_latest)
        code, telemetry, driver, _engine = self._run_with_fakes(
            rt, telemetry=telemetry, driver=driver, max_seconds=0.1)
        self.assertEqual(code, 0)
        self.assertGreaterEqual(telemetry.calls, 6)
        self.assertEqual(driver.zeros, 0)
        self.assertEqual(driver.target, (0.0, 0.0, 0.0, 0.0))
        self.assertEqual(observed, [True])
        self.assertTrue(rt.time_limit_reached)

    def test_no_signal_after_active_output_confirms_zero_without_counting_error(self):
        rt = runtime.Runtime(auto_drive=True)
        def after_latest(calls):
            if calls == 2:
                rt.request_stop()
        telemetry = FakeTelemetry([object(), None], after_latest=after_latest)
        code, telemetry, driver, _engine = self._run_with_fakes(
            rt, telemetry=telemetry, on_frame=lambda *_: None)
        self.assertEqual(code, 0)
        self.assertEqual(telemetry.calls, 2)
        self.assertEqual(driver.zeros, 1)


if __name__ == "__main__":
    unittest.main()
