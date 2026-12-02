"""Offline tests for HapticsEngine calculations and state transitions."""

import math
import sys
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import haptics_engine


class HapticsMathTests(unittest.TestCase):
    def test_num_replaces_invalid_and_non_finite_values(self):
        for value in (None, "bad", float("nan"), float("inf"), -float("inf")):
            self.assertEqual(haptics_engine._num(value), 0.0)
        self.assertEqual(haptics_engine._num("0.75"), 0.75)

    def test_scale_and_smoothstep_clamp_boundaries(self):
        self.assertEqual(haptics_engine._scale(0.1, 0.2, 0.8), 0.0)
        self.assertAlmostEqual(haptics_engine._scale(0.5, 0.2, 0.8), 0.5)
        self.assertEqual(haptics_engine._scale(1.0, 0.2, 0.8), 1.0)
        self.assertEqual(haptics_engine._smoothstep(0.2, 0.8, 0.1), 0.0)
        self.assertEqual(haptics_engine._smoothstep(0.2, 0.8, 0.9), 1.0)

    def test_mix_uses_primary_and_caps_secondary(self):
        value, used = haptics_engine._mix([
            ("primary", 0.6), ("secondary", 0.4), ("ignored", 0.3),
        ])
        self.assertAlmostEqual(value, haptics_engine._soft_clip(0.85))
        self.assertEqual(used, [("primary", 0.6), ("secondary", 0.25)])


class HapticsEngineTests(unittest.TestCase):
    def test_pressure_floor_maps_brake_and_throttle_to_expected_channels(self):
        engine = haptics_engine.HapticsEngine()
        motors = engine.update(
            haptics_engine._snapshot(brake=1.0, throttle=1.0), now=1.0
        )
        self.assertAlmostEqual(motors.left_grip, 0.0)
        self.assertAlmostEqual(motors.right_grip, 0.0)
        self.assertAlmostEqual(motors.left_trigger, haptics_engine.PRESSURE_FLOOR_REFERENCE)
        self.assertAlmostEqual(motors.right_trigger, haptics_engine.THROTTLE_FLOOR_REFERENCE)

    def test_pressure_floor_fades_out_below_low_speed_threshold(self):
        engine = haptics_engine.HapticsEngine()
        motors = engine.update(
            haptics_engine._snapshot(speed_kmh=0.0, brake=1.0, throttle=1.0),
            now=1.0,
        )
        self.assertEqual(motors.left_trigger, 0.0)
        self.assertEqual(motors.right_trigger, 0.0)

    def test_road_texture_scales_to_both_grips(self):
        engine = haptics_engine.HapticsEngine({"grip_road": 2.0})
        motors = engine.update(
            haptics_engine._snapshot(g_vibrations=haptics_engine.G_VIBRATION_FULL),
            now=1.0,
        )
        expected = 2.0 * haptics_engine.GRIP_ROAD_REFERENCE
        self.assertAlmostEqual(motors.left_grip, expected)
        self.assertAlmostEqual(motors.right_grip, expected)

    def test_abs_event_is_a_short_pulse_not_a_continuous_output(self):
        engine = haptics_engine.HapticsEngine()
        snap = haptics_engine._snapshot(abs_level=1.0)
        active = engine.update(snap, now=1.0)
        released = engine.update(snap, now=1.0 + haptics_engine.EVENT_DURATION + 0.01)
        self.assertAlmostEqual(
            active.left_trigger,
            haptics_engine._soft_clip(haptics_engine.EVENT_AMPLITUDE),
        )
        self.assertAlmostEqual(released.left_trigger, 0.0)

    def test_rear_slip_attack_and_release_envelope(self):
        engine = haptics_engine.HapticsEngine()
        slipping = haptics_engine._snapshot(slip_ratio=(0.0, 0.0, 0.8, 0.8))
        recovered = haptics_engine._snapshot()
        active = engine.update(slipping, now=1.0)
        decaying = engine.update(recovered, now=1.0 + haptics_engine.REAR_RELEASE / 2)
        self.assertAlmostEqual(
            active.right_trigger,
            haptics_engine._soft_clip(haptics_engine.EVENT_AMPLITUDE),
        )
        self.assertGreater(decaying.right_trigger, 0.0)
        self.assertLess(decaying.right_trigger, active.right_trigger)

    def test_reset_clears_envelopes_timing_and_debug_state(self):
        engine = haptics_engine.HapticsEngine()
        engine.update(
            haptics_engine._snapshot(slip_ratio=(0.0, 0.0, 0.8, 0.8), abs_level=1.0),
            now=5.0,
        )
        engine.reset()
        self.assertIsNone(engine._last_update)
        self.assertEqual(engine._rear_level, 0.0)
        self.assertEqual(engine._understeer_level, 0.0)
        self.assertEqual(engine._loss_level, 0.0)
        self.assertEqual(engine._loss_evidence, 0.0)
        self.assertEqual(engine._grip_peak, [0.0, 0.0])
        self.assertEqual(engine.last_trace, {})
        self.assertEqual(engine.last_metrics, {})

    def test_all_motor_outputs_remain_finite_and_within_zero_to_one(self):
        engine = haptics_engine.HapticsEngine()
        snap = haptics_engine._snapshot(
            throttle=float("nan"), brake=float("inf"),
            g_vibrations=float("nan"),
            slip_ratio=(float("nan"), float("inf"), 99.0, -99.0),
            slip_angle=(float("inf"), -float("inf"), float("nan"), 99.0),
        )
        motors = engine.update(snap, now=1.0)
        for value in motors:
            self.assertTrue(math.isfinite(value))
            self.assertGreaterEqual(value, 0.0)
            self.assertLessEqual(value, 1.0)


if __name__ == "__main__":
    unittest.main()
