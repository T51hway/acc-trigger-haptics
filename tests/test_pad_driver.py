"""Offline tests for PadDriver values, HID packets and link handling."""

import sys
import threading
import unittest
from pathlib import Path
from unittest import mock


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pad_driver


class PadDriverValueTests(unittest.TestCase):
    def test_levels_clamp_round_and_replace_invalid_values(self):
        self.assertEqual(
            pad_driver._levels((-1, 0.124, 0.125, 2)),
            (0, 12, 13, 100),
        )
        self.assertEqual(pad_driver._levels((None, "bad", 0.5, 1)),
                         (0, 0, 50, 100))

    def test_packet_uses_hardware_channel_order_and_fixed_tail(self):
        packet = pad_driver._packet((11, 22, 33, 44))
        self.assertEqual(
            packet,
            bytes((0x03, 0x0F, 33, 44, 11, 22, 0xFF, 0x00, 0xEB)),
        )
        self.assertEqual(len(packet), 9)

    def test_set_vibration_replaces_all_four_targets(self):
        driver = pad_driver.PadDriver(log=None)
        driver.set_vibration(left_grip=0.7, right_trigger=0.4)
        self.assertEqual(driver._target, (0.7, 0.0, 0.0, 0.4))
        driver.set_vibration(right_grip=0.3)
        self.assertEqual(driver._target, (0.0, 0.3, 0.0, 0.0))

    def test_transition_to_zero_wakes_writer(self):
        driver = pad_driver.PadDriver(log=None)
        driver._target = (0.2, 0.0, 0.0, 0.0)
        with mock.patch.object(driver._cond, "notify_all") as notify:
            driver.set_vibration()
        self.assertEqual(driver._target, (0.0, 0.0, 0.0, 0.0))
        notify.assert_called_once_with()


class PadDriverLinkTests(unittest.TestCase):
    def test_tick_writes_active_levels_each_tick(self):
        driver = pad_driver.PadDriver(log=None)
        driver._handle = object()
        driver._write_levels = mock.Mock(return_value=True)
        with mock.patch.object(pad_driver.time, "perf_counter", return_value=10.0):
            driver._tick((0.5, 0.0, 0.0, 0.0))
            driver._tick((0.5, 0.0, 0.0, 0.0))
        self.assertEqual(driver._write_levels.call_args_list, [
            mock.call((50, 0, 0, 0)),
            mock.call((50, 0, 0, 0)),
        ])

    def test_tick_skips_redundant_zero_until_idle_probe(self):
        driver = pad_driver.PadDriver(log=None)
        driver._handle = object()
        driver._last_sent = (0, 0, 0, 0)
        driver._last_send_at = 10.0
        driver._write_levels = mock.Mock(return_value=True)
        with mock.patch.object(pad_driver.time, "perf_counter", side_effect=(10.5, 11.1, 11.1)):
            driver._tick((0.0, 0.0, 0.0, 0.0))
            driver._tick((0.0, 0.0, 0.0, 0.0))
        driver._write_levels.assert_called_once_with((0, 0, 0, 0))

    def test_write_failure_drops_handle_and_retains_historical_last_sent(self):
        driver = pad_driver.PadDriver(log=None)
        handle = object()
        driver._handle = handle
        driver._last_sent = (40, 0, 0, 0)
        def failed_write(_levels):
            driver._record_write_failure("mock write failure")
            return False
        driver._write_levels = mock.Mock(side_effect=failed_write)
        with mock.patch.object(pad_driver, "_close_handle") as close_handle, \
                mock.patch.object(pad_driver, "t", side_effect=lambda key, *args: key):
            driver._tick((0.4, 0.0, 0.0, 0.0))
        self.assertIsNone(driver._handle)
        self.assertEqual(driver.status()["last_sent"], (40, 0, 0, 0))
        self.assertEqual(driver.status()["write_error_generation"], 1)
        self.assertEqual(driver.status()["last_error"], "mock write failure")
        close_handle.assert_called_once_with(handle)

    def test_zero_ack_requires_current_request_write(self):
        driver = pad_driver.PadDriver(log=None)
        driver._handle = object()
        request_id = driver.request_zero()
        self.assertEqual(driver._zero_ack_generation, 0)
        driver._write_levels = mock.Mock(return_value=True)
        driver._tick((0.0, 0.0, 0.0, 0.0), 0)
        self.assertTrue(driver.wait_zero_ack(request_id, timeout=0))

    def test_tick_retries_connection_after_reconnect_interval(self):
        driver = pad_driver.PadDriver(log=None)
        driver._next_connect_at = 10.0
        driver._handle = None
        def connect():
            driver._handle = object()
            return True
        driver._connect = mock.Mock(side_effect=connect)
        driver._write_levels = mock.Mock(return_value=True)
        with mock.patch.object(pad_driver.time, "perf_counter",
                               side_effect=(9.9, 11.1, 11.1)):
            driver._tick((0.2, 0.0, 0.0, 0.0))
            driver._connect.assert_not_called()
            driver._tick((0.2, 0.0, 0.0, 0.0))
        driver._connect.assert_called_once_with()
        driver._write_levels.assert_called_once_with((20, 0, 0, 0))

    def test_connect_tries_candidates_until_zero_probe_succeeds(self):
        driver = pad_driver.PadDriver(log=None)
        first, second = object(), object()
        with mock.patch.object(pad_driver, "_enumerate_hid_paths",
                               return_value=[("bad", 1), ("good", 2)]), \
                mock.patch.object(pad_driver, "_open_hid",
                                  side_effect=[first, second]) as open_hid, \
                mock.patch.object(pad_driver, "_close_handle") as close_handle, \
                mock.patch.object(driver, "_write_levels", side_effect=[False, True]) as write:
            with mock.patch.object(pad_driver.time, "perf_counter", return_value=5.0):
                self.assertTrue(driver._connect())
        self.assertEqual(open_hid.call_args_list, [
            mock.call("bad", writable=True),
            mock.call("good", writable=True),
        ])
        close_handle.assert_called_once_with(first)
        self.assertIs(driver._handle, second)
        self.assertEqual(driver._path, "good")
        self.assertEqual(driver._product_id, 2)

    def test_connect_zero_probe_does_not_acknowledge_target_generation(self):
        driver = pad_driver.PadDriver(log=None)
        generation = driver.set_vibration(left_grip=0.5)
        with mock.patch.object(pad_driver, "_enumerate_hid_paths",
                               return_value=[("path", 7)]), \
                mock.patch.object(pad_driver, "_open_hid", return_value=object()), \
                mock.patch.object(pad_driver, "_close_handle"), \
                mock.patch.object(driver, "_write_levels", return_value=True), \
                mock.patch.object(driver, "_say"):
            self.assertTrue(driver._connect())
        self.assertFalse(driver.wait_write_ack(generation, timeout=0))
        self.assertEqual(driver._write_ack_generation, 0)

    def test_connect_probe_failure_then_success_does_not_poison_write_error(self):
        driver = pad_driver.PadDriver(log=None)
        first, second = object(), object()
        writes = []

        def fake_write(_handle, _packet, size, written, _overlapped):
            writes.append(size)
            if len(writes) == 1:
                return 0
            written._obj.value = size
            return 1

        fake_k32 = mock.Mock()
        fake_k32.WriteFile.side_effect = fake_write
        with mock.patch.object(pad_driver, "_enumerate_hid_paths",
                               return_value=[("bad", 1), ("good", 2)]), \
                mock.patch.object(pad_driver, "_open_hid",
                                  side_effect=[first, second]), \
                mock.patch.object(pad_driver, "_close_handle") as close_handle, \
                mock.patch.object(pad_driver, "_k32", fake_k32), \
                mock.patch.object(driver, "_say"):
            self.assertTrue(driver._connect())

        self.assertIs(driver._handle, second)
        self.assertTrue(driver.connected)
        self.assertEqual(driver.status()["write_error_generation"], 0)
        self.assertIsNone(driver.status()["last_error"])
        close_handle.assert_called_once_with(first)
        self.assertEqual(len(writes), 2)

    def test_connect_probe_exception_then_success_does_not_poison_write_error(self):
        driver = pad_driver.PadDriver(log=None)
        first, second = object(), object()
        writes = []

        def fake_write(_handle, _packet, size, written, _overlapped):
            writes.append(size)
            if len(writes) == 1:
                raise OSError("probe write exception")
            written._obj.value = size
            return 1

        fake_k32 = mock.Mock()
        fake_k32.WriteFile.side_effect = fake_write
        with mock.patch.object(pad_driver, "_enumerate_hid_paths",
                               return_value=[("bad", 1), ("good", 2)]), \
                mock.patch.object(pad_driver, "_open_hid",
                                  side_effect=[first, second]), \
                mock.patch.object(pad_driver, "_close_handle") as close_handle, \
                mock.patch.object(pad_driver, "_k32", fake_k32), \
                mock.patch.object(driver, "_say"):
            self.assertTrue(driver._connect())

        self.assertIs(driver._handle, second)
        self.assertTrue(driver.connected)
        self.assertEqual(driver.status()["write_error_generation"], 0)
        self.assertIsNone(driver.status()["last_error"])
        close_handle.assert_called_once_with(first)
        self.assertEqual(len(writes), 2)

    def test_clear_target_after_disconnect_does_not_restore_old_output(self):
        driver = pad_driver.PadDriver(log=None)
        driver.set_vibration(left_grip=0.6)
        driver._last_sent = (60, 0, 0, 0)
        driver._handle = None
        driver._connected = False

        # Same non-blocking target clear used by Runtime Stop.
        driver.set_vibration(0.0, 0.0, 0.0, 0.0)
        self.assertEqual(driver._target, (0.0, 0.0, 0.0, 0.0))

        # Simulate a successful automatic reconnect and the next writer tick.
        driver._handle = object()
        driver._write_levels = mock.Mock(return_value=True)
        driver._tick(driver._target)
        driver._write_levels.assert_called_once_with((0, 0, 0, 0))

    def test_active_write_failure_still_records_write_error(self):
        driver = pad_driver.PadDriver(log=None)
        driver._handle = object()
        fake_k32 = mock.Mock()
        fake_k32.WriteFile.return_value = 0
        with mock.patch.object(pad_driver, "_k32", fake_k32):
            self.assertFalse(driver._write_levels((10, 0, 0, 0)))
        self.assertEqual(driver.status()["write_error_generation"], 1)
        self.assertIsNotNone(driver.status()["last_error"])

    def test_target_generation_is_acknowledged_only_after_its_report_write(self):
        driver = pad_driver.PadDriver(log=None)
        driver._handle = object()
        generation = driver.set_vibration(left_grip=0.5)
        driver._write_levels = mock.Mock(return_value=True)
        driver._tick((0.5, 0, 0, 0), generation)
        self.assertTrue(driver.wait_write_ack(generation, timeout=0))
        self.assertEqual(driver._write_ack_generation, generation)

    def test_zero_ack_timeout_cannot_be_replaced_by_a_late_write(self):
        driver = pad_driver.PadDriver(log=None)
        driver._handle = object()
        request_id = driver.request_zero()
        self.assertFalse(driver.wait_zero_ack(request_id, timeout=0))
        driver._write_levels = mock.Mock(return_value=True)
        driver._tick((0, 0, 0, 0), 0)
        self.assertFalse(driver.wait_zero_ack(request_id, timeout=0))

    def test_unexpected_writer_exception_is_published_as_fatal_state(self):
        driver = pad_driver.PadDriver(log=None)
        def fail_tick(_target, _generation=None):
            with driver._cond:
                driver._stopping = True
            raise RuntimeError("unexpected writer error")
        driver._tick = fail_tick
        driver._cleanup_writer_resources = mock.Mock()
        thread = threading.Thread(target=driver._writer_loop,
                                  name="test-failing-writer")
        driver._thread = thread
        with mock.patch.object(driver, "_say"):
            thread.start()
            thread.join(1.0)
        self.assertFalse(thread.is_alive())
        self.assertEqual(driver.status()["writer_error_generation"], 1)
        self.assertEqual(driver.status()["last_error"], "unexpected writer error")

    def test_zero_request_failure_is_terminal_and_not_replaced_by_later_ack(self):
        driver = pad_driver.PadDriver(log=None)
        driver._handle = object()
        first = driver.request_zero()
        driver._write_levels = mock.Mock(return_value=False)
        with mock.patch.object(driver, "_drop_link"):
            driver._tick((0, 0, 0, 0), 0)
        self.assertFalse(driver.wait_zero_ack(first, timeout=0))

        driver._handle = object()
        second = driver.request_zero()
        driver._write_levels = mock.Mock(return_value=True)
        driver._tick((0, 0, 0, 0), 0)
        self.assertFalse(driver.wait_zero_ack(first, timeout=0))
        self.assertTrue(driver.wait_zero_ack(second, timeout=0))

    def test_write_failure_advances_generation_once_and_retains_diagnostic(self):
        driver = pad_driver.PadDriver(log=None)
        driver._handle = object()
        def failed_write(_levels):
            driver._record_write_failure("mock write failure")
            return False
        driver._write_levels = mock.Mock(side_effect=failed_write)
        with mock.patch.object(driver, "_drop_link"):
            driver._tick((0.5, 0, 0, 0), 0)
        status = driver.status()
        self.assertEqual(status["write_error_generation"], 1)
        self.assertEqual(status["last_error"], "mock write failure")


if __name__ == "__main__":
    unittest.main()
