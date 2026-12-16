"""Offline tests for tuning TOML loading and panel-safe editing."""

import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import haptics_engine
import panel


class TuningLoadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "tuning.toml"

    def tearDown(self):
        self.temp.cleanup()

    def test_missing_file_without_fallback_uses_defaults(self):
        ok, tuning = haptics_engine.load_tuning_result(self.path)
        self.assertTrue(ok)
        self.assertEqual(tuning, haptics_engine.DEFAULT_TUNING)

    def test_missing_file_with_fallback_preserves_last_good_values(self):
        fallback = dict(haptics_engine.DEFAULT_TUNING, grip_road=2.5)
        messages = []
        ok, tuning = haptics_engine.load_tuning_result(
            self.path, fallback=fallback, report=messages.append
        )
        self.assertFalse(ok)
        self.assertEqual(tuning, fallback)
        self.assertTrue(messages)

    def test_invalid_toml_uses_fallback_without_partial_update(self):
        self.path.write_text("grip_road = [broken\n", encoding="utf-8")
        fallback = dict(haptics_engine.DEFAULT_TUNING, grip_road=2.25)
        ok, tuning = haptics_engine.load_tuning_result(
            self.path, fallback=fallback, report=lambda _message: None
        )
        self.assertFalse(ok)
        self.assertEqual(tuning, fallback)

    def test_unknown_keys_are_reported_and_ignored(self):
        self.path.write_text("grip_road = 1.5\nfuture_option = 7\n", encoding="utf-8")
        messages = []
        ok, tuning = haptics_engine.load_tuning_result(
            self.path, report=messages.append
        )
        self.assertTrue(ok)
        self.assertEqual(tuning["grip_road"], 1.5)
        self.assertNotIn("future_option", tuning)
        self.assertTrue(any("future_option" in message for message in messages))

    def test_invalid_non_finite_values_are_ignored_and_ranges_are_clamped(self):
        self.path.write_text(
            "grip_road = 99\ntrigger_floor = nan\n"
            "throttle_floor = -5\ntrigger_event = 0.4\n",
            encoding="utf-8",
        )
        messages = []
        ok, tuning = haptics_engine.load_tuning_result(
            self.path, report=messages.append
        )
        self.assertTrue(ok)
        self.assertEqual(tuning["grip_road"], 4.0)
        self.assertEqual(tuning["trigger_floor"],
                         haptics_engine.DEFAULT_TUNING["trigger_floor"])
        self.assertEqual(tuning["throttle_floor"], 0.0)
        self.assertEqual(tuning["trigger_event"], 0.4)
        self.assertGreaterEqual(len(messages), 3)

    def test_bool_values_are_rejected_and_valid_neighbors_still_apply(self):
        self.path.write_text(
            "grip_road = true\n"
            "trigger_floor = false\n"
            "throttle_floor = 1.25\n"
            "trigger_event = 0.40\n",
            encoding="utf-8",
        )
        messages = []
        ok, tuning = haptics_engine.load_tuning_result(
            self.path, report=messages.append
        )
        self.assertTrue(ok)
        self.assertEqual(tuning["grip_road"],
                         haptics_engine.DEFAULT_TUNING["grip_road"])
        self.assertEqual(tuning["trigger_floor"],
                         haptics_engine.DEFAULT_TUNING["trigger_floor"])
        self.assertEqual(tuning["throttle_floor"], 1.25)
        self.assertEqual(tuning["trigger_event"], 0.40)
        self.assertTrue(any("grip_road" in message for message in messages))
        self.assertTrue(any("trigger_floor" in message
                            for message in messages))

    def test_hot_reload_bool_item_ignored_and_file_fallback_kept(self):
        self.path.write_text(
            "grip_road = 1.60\ntrigger_floor = 0.80\n", encoding="utf-8")
        ok, previous = haptics_engine.load_tuning_result(self.path)
        self.assertTrue(ok)
        self.assertEqual(previous["grip_road"], 1.60)
        self.assertEqual(previous["trigger_floor"], 0.80)

        self.path.write_text(
            "grip_road = true\ntrigger_floor = 0.90\n", encoding="utf-8")
        messages = []
        ok, updated = haptics_engine.load_tuning_result(
            self.path, fallback=previous, report=messages.append)
        self.assertTrue(ok)
        self.assertEqual(updated["grip_road"],
                         haptics_engine.DEFAULT_TUNING["grip_road"])
        self.assertEqual(updated["trigger_floor"], 0.90)
        self.assertTrue(any("grip_road" in message for message in messages))

        # An unreadable file keeps the last good value passed as fallback.
        self.path.write_text("grip_road = [broken\n", encoding="utf-8")
        messages = []
        ok, recovered = haptics_engine.load_tuning_result(
            self.path, fallback=updated, report=messages.append)
        self.assertFalse(ok)
        self.assertEqual(recovered, updated)
        self.assertTrue(messages)

        self.path.unlink()
        messages = []
        ok, recovered = haptics_engine.load_tuning_result(
            self.path, fallback=previous, report=messages.append)
        self.assertFalse(ok)
        self.assertEqual(recovered, previous)
        self.assertTrue(messages)


class TuningSaveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "tuning.toml"

    def tearDown(self):
        self.temp.cleanup()

    def test_save_updates_values_and_preserves_comments_and_unknown_content(self):
        original = (
            "# keep this header\n"
            "grip_road = 1.00 # keep this comment\n"
            "custom_note = \"hello\"\n"
            "\n[other]\nvalue = 9\n"
        )
        self.path.write_text(original, encoding="utf-8")
        panel.save_values(self.path, {"grip_road": 2.25, "loss_gain": 0.75})
        updated = self.path.read_text(encoding="utf-8")
        self.assertIn("# keep this header", updated)
        self.assertIn("# keep this comment", updated)
        self.assertIn('custom_note = "hello"', updated)
        self.assertIn("[other]", updated)
        self.assertIn("loss_gain = 0.75", updated)
        import tomllib
        parsed = tomllib.loads(updated)
        self.assertEqual(parsed["grip_road"], 2.25)
        self.assertEqual(parsed["loss_gain"], 0.75)
        self.assertEqual(parsed["other"]["value"], 9)

    def test_invalid_toml_is_rejected_without_changing_original(self):
        original = "grip_road = [invalid\n"
        self.path.write_text(original, encoding="utf-8")
        with self.assertRaises(ValueError):
            panel.save_values(self.path, {"grip_road": 2.0})
        self.assertEqual(self.path.read_text(encoding="utf-8"), original)

    def test_existing_non_numeric_value_is_rejected_without_rewrite(self):
        original = 'grip_road = "high"\n'
        self.path.write_text(original, encoding="utf-8")
        with self.assertRaises(ValueError):
            panel.save_values(self.path, {"grip_road": 2.0})
        self.assertEqual(self.path.read_text(encoding="utf-8"), original)

    def test_existing_bool_value_is_rejected_without_rewrite(self):
        original = "grip_road = true\n"
        self.path.write_text(original, encoding="utf-8")
        with self.assertRaises(ValueError):
            panel.save_values(self.path, {"grip_road": 2.0})
        self.assertEqual(self.path.read_text(encoding="utf-8"), original)

    def test_missing_config_is_created_before_saving(self):
        panel.save_values(self.path, {"grip_road": 1.75})
        self.assertTrue(self.path.exists())
        import tomllib
        parsed = tomllib.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(parsed["grip_road"], 1.75)
        self.assertIn("trigger_floor", parsed)


if __name__ == "__main__":
    unittest.main()
