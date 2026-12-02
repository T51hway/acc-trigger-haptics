"""Offline tests for ACC shared-memory parsing and freshness handling."""

import struct
import sys
import unittest
from pathlib import Path
from unittest import mock


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import acc_telemetry


def make_page(packet_id=1, **values):
    """Build a synthetic ACC physics page using the production field table."""
    raw = bytearray(acc_telemetry.PHYSICS_PAGE_SIZE)
    supplied = {"packet_id": packet_id}
    supplied.update(values)
    for name, kind, offset in acc_telemetry.SCALARS:
        value = supplied.get(name, 0)
        struct.pack_into("<i" if kind == "i" else "<f", raw, offset, value)
    for name, offset in acc_telemetry.VECTORS:
        struct.pack_into("<4f", raw, offset, *supplied.get(name, (0, 0, 0, 0)))
    for name, offset in acc_telemetry.VEC3:
        struct.pack_into("<3f", raw, offset, *supplied.get(name, (0, 0, 0)))
    return bytes(raw)


class AccTelemetryParsingTests(unittest.TestCase):
    def test_parse_reads_scalar_vector_and_vec3_offsets(self):
        raw = make_page(
            packet_id=123,
            throttle=0.75,
            brake=0.25,
            gear_raw=4,
            rpm=7200,
            speed_kmh=186.5,
            wheel_load=(1.0, 2.0, 3.0, 4.0),
            acc_g=(0.1, 0.2, 0.3),
        )
        snap = acc_telemetry._parse(raw, received_at=42.5)
        self.assertEqual(snap.packet_id, 123)
        self.assertAlmostEqual(snap.throttle, 0.75)
        self.assertAlmostEqual(snap.brake, 0.25)
        self.assertEqual(snap.gear_raw, 4)
        self.assertEqual(snap.rpm, 7200)
        self.assertAlmostEqual(snap.speed_kmh, 186.5)
        self.assertEqual(snap.wheel_load, (1.0, 2.0, 3.0, 4.0))
        for actual, expected in zip(snap.acc_g, (0.1, 0.2, 0.3)):
            self.assertAlmostEqual(actual, expected)
        self.assertEqual(snap.received_at, 42.5)

    def test_parse_rejects_page_shorter_than_required_fields(self):
        with self.assertRaises(struct.error):
            acc_telemetry._parse(b"\x00" * 32, received_at=1.0)

    def test_gear_and_vibration_properties_follow_snapshot_contract(self):
        snap = acc_telemetry._parse(make_page(
            gear_raw=0,
            kerb_vibration=-0.08,
            slip_vibrations=-0.6,
            g_vibrations=3.75,
            abs_vibrations=-1.0,
        ), received_at=1.0)
        self.assertEqual((snap.gear, snap.gear_label), (-1, "R"))
        self.assertAlmostEqual(snap.kerb_level, 0.0)
        self.assertAlmostEqual(snap.slip_vibration_level, 0.6)
        self.assertAlmostEqual(snap.g_vibration_level, 0.5)
        self.assertEqual(snap.abs_vibration_level, 1.0)


class AccTelemetryFreshnessTests(unittest.TestCase):
    def make_connected(self, telemetry):
        telemetry._handle = object()
        telemetry._addr = 1  # fake non-null mapped address; no OS mapping used

    def test_same_packet_is_returned_until_stale_threshold(self):
        telemetry = acc_telemetry.AccTelemetry(log=None, stale_after=0.5,
                                               close_after=10.0)
        self.make_connected(telemetry)
        page = make_page(packet_id=7, speed_kmh=80.0)
        telemetry._read_page = mock.Mock(return_value=page)
        with mock.patch.object(acc_telemetry.time, "perf_counter",
                               side_effect=(100.0, 100.3, 100.6)):
            first = telemetry.latest()
            second = telemetry.latest()
            stale = telemetry.latest()
        self.assertIsNotNone(first)
        self.assertIsNotNone(second)
        self.assertEqual(first.packet_id, second.packet_id)
        self.assertIsNone(stale)
        self.assertEqual(telemetry._state, "stale")

    def test_packet_id_change_recovers_from_stale(self):
        telemetry = acc_telemetry.AccTelemetry(log=None, stale_after=0.5,
                                               close_after=10.0)
        self.make_connected(telemetry)
        pages = [make_page(packet_id=10), make_page(packet_id=10),
                 make_page(packet_id=11, speed_kmh=95.0)]
        telemetry._read_page = mock.Mock(side_effect=pages)
        with mock.patch.object(acc_telemetry.time, "perf_counter",
                               side_effect=(20.0, 20.6, 20.7)):
            first = telemetry.latest()
            stale = telemetry.latest()
            recovered = telemetry.latest()
        self.assertIsNotNone(first)
        self.assertIsNone(stale)
        self.assertIsNotNone(recovered)
        self.assertEqual(recovered.packet_id, 11)
        self.assertAlmostEqual(recovered.speed_kmh, 95.0)
        self.assertEqual(telemetry._state, "live")

    def test_close_after_stale_detaches_mapping_and_requires_fresh_packet(self):
        telemetry = acc_telemetry.AccTelemetry(log=None, stale_after=0.5,
                                               close_after=1.0)
        self.make_connected(telemetry)
        handle = telemetry._handle
        telemetry._read_page = mock.Mock(return_value=make_page(packet_id=3))
        with mock.patch.object(acc_telemetry.time, "perf_counter",
                               side_effect=(10.0, 11.1)), \
                mock.patch.object(acc_telemetry._k32, "UnmapViewOfFile") as unmap, \
                mock.patch.object(acc_telemetry._k32, "CloseHandle") as close_handle:
            self.assertIsNotNone(telemetry.latest())
            self.assertIsNone(telemetry.latest())
        self.assertFalse(telemetry.connected)
        self.assertTrue(telemetry._need_fresh)
        unmap.assert_called_once_with(1)
        close_handle.assert_called_once_with(handle)


if __name__ == "__main__":
    unittest.main()
