"""PadDriver shutdown ownership regression tests (Windows-safe mocks)."""

import sys
import threading
import unittest
from pathlib import Path
from unittest import mock


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pad_driver


class PadDriverLifecycleTests(unittest.TestCase):
    def _start_blocked_writer(self, driver):
        entered_write = threading.Event()
        release_write = threading.Event()

        def blocked_tick(_target, _generation=None):
            entered_write.set()
            release_write.wait(2.0)

        driver._tick = blocked_tick
        handle = object()
        driver._handle = handle
        driver._mutex = object()
        driver._write_levels = mock.Mock(return_value=True)
        driver._release_instance_lock = mock.Mock()
        thread = threading.Thread(target=driver._writer_loop, name="test-pad-writer")
        driver._thread = thread
        thread.start()
        self.assertTrue(entered_write.wait(1.0), "writer did not enter tick")
        return thread, release_write, handle

    def test_stop_timeout_does_not_close_handle_used_by_writer(self):
        driver = pad_driver.PadDriver(log=None)
        with mock.patch.object(pad_driver, "_close_handle") as close_handle, \
                mock.patch.object(pad_driver, "STOP_JOIN_TIMEOUT", 0.01):
            thread, release_write, handle = self._start_blocked_writer(driver)
            driver.stop()

            self.assertTrue(thread.is_alive())
            self.assertIs(driver._handle, handle)
            self.assertEqual(driver._write_levels.call_count, 0)
            close_handle.assert_not_called()
            driver._release_instance_lock.assert_not_called()

            release_write.set()
            thread.join(1.0)
            self.assertFalse(thread.is_alive())

            driver._write_levels.assert_called_once_with((0, 0, 0, 0))
            close_handle.assert_called_once_with(handle)
            driver._release_instance_lock.assert_called_once_with()
            self.assertIsNone(driver._handle)
            self.assertIsNone(driver._thread)

    def test_console_handler_only_signals_writer(self):
        driver = pad_driver.PadDriver(log=None)
        with mock.patch.object(pad_driver, "_close_handle") as close_handle, \
                mock.patch.object(pad_driver, "STOP_JOIN_TIMEOUT", 0.01):
            thread, release_write, handle = self._start_blocked_writer(driver)
            result = driver._on_console_event(pad_driver.CTRL_CLOSE_EVENT)

            self.assertFalse(result)
            self.assertTrue(driver._stopping)
            self.assertTrue(thread.is_alive())
            driver._write_levels.assert_not_called()
            close_handle.assert_not_called()

            release_write.set()
            thread.join(1.0)
            self.assertFalse(thread.is_alive())
            driver._write_levels.assert_called_once_with((0, 0, 0, 0))
            close_handle.assert_called_once_with(handle)
            driver._release_instance_lock.assert_called_once_with()

    def test_final_zero_write_failure_is_reported_after_other_cleanup(self):
        driver = pad_driver.PadDriver(log=None)
        handle = object()
        driver._handle = handle
        def failed_zero(_levels):
            driver._record_write_failure("final zero write failed")
            return False
        driver._write_levels = mock.Mock(side_effect=failed_zero)
        driver._release_instance_lock = mock.Mock()
        driver._uninstall_close_handler = mock.Mock()
        with mock.patch.object(pad_driver, "_close_handle") as close_handle:
            driver._cleanup_writer_resources()
            with self.assertRaises(pad_driver.PadError):
                driver.stop()
        close_handle.assert_called_once_with(handle)
        driver._uninstall_close_handler.assert_called_once_with()
        driver._release_instance_lock.assert_called_once_with()
        self.assertEqual(driver.status()["write_error_generation"], 1)


if __name__ == "__main__":
    unittest.main()
