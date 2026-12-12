"""Focused checks for the original center layout, black panels and night palette."""

import io
import json
import unittest
import zipfile

import numpy as np
from PIL import Image

from src import create_previews as previews


class DashboardRevisionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dash, cls.images = previews.load_package()
        cls.exprs = previews.expressions(cls.dash)
        cls.compositor = previews.Compositor(cls.dash, cls.images)

    def test_both_controls_toggle_every_item_and_keep_live_telemetry(self):
        # A held/released button retains its count; only another press toggles.
        controls = [
            ("Day", 0, False), ("Day", 1, True), ("Day", 1, True),
            ("Day", 2, False), ("Night", 2, True), ("Night", 3, False),
            ("Night", 4, True), ("Day", 4, False),
        ]
        scenarios = [
            dict(previews.SCENARIOS["race"], **{previews.DAY_NIGHT: mode, previews.ACTION_A: count})
            for mode, count, _ in controls
        ]
        results = previews.evaluate(self.exprs, scenarios)
        day = results[0]
        for (_, _, night), result in zip(controls, results):
            for expr, name in day.items():
                expected = name + "_night" if night and name != previews.BLANK else name
                self.assertEqual(result[expr], expected)
        for screen in self.dash["Screens"]:
            for item in screen["Items"]:
                self.assertIsNotNone(previews.image_binding(item), item["Name"])
                self.assertLessEqual(item["MinimumRefreshIntervalMS"], 100)
        live = dict(scenarios[1], **previews.gamedata(
            SpeedLocal=231, Gear="6", CarSettings_MaxGears=6,
            Rpms=1000, MaxRpm=6000, FuelPercent=0,
        ))
        changed = previews.evaluate(self.exprs, [live])[0]
        by_name = {item["Name"]: changed[previews.image_binding(item)]
                   for item in self.dash["Screens"][0]["Items"]}
        self.assertEqual(
            {name: by_name[name] for name in ("spd0", "spd1", "spd2", "gsel", "tach", "fuel")},
            {"spd0": "sd_2_night", "spd1": "sd_3_night", "spd2": "sd_1_night",
             "gsel": "gsel_6_7_night", "tach": "tach_4_night", "fuel": previews.BLANK},
        )

    def test_black_panels_and_all_assets_have_low_glare_twins(self):
        for name, data in self.images.items():
            if name == previews.BLANK or name.endswith("_night"):
                continue
            with self.subTest(image=name):
                day = np.asarray(Image.open(io.BytesIO(data)).convert("RGBA"))
                night = np.asarray(Image.open(io.BytesIO(self.images[name + "_night"])).convert("RGBA"))
                np.testing.assert_array_equal(day[:, :, 3], night[:, :, 3])
                black = np.all(day[:, :, :3] == 0, axis=2)
                self.assertTrue(np.all(night[:, :, :3][black] == 0))
                self.assertLessEqual(int(night[:, :, :3].max()), 150)
                weights = np.array([0.2126, 0.7152, 0.0722])
                day_luma = (day[:, :, :3] @ weights).mean()
                night_luma = (night[:, :, :3] @ weights).mean()
                self.assertGreater(day_luma, 0)
                self.assertGreater(night_luma, 0)
                self.assertLess(night_luma, day_luma * 0.75)
        points = [(15, 52), (300, 53), (500, 80), (930, 53), (1150, 280),
                  (624, 350), (468, 400), (60, 480), (1040, 485)]
        scenarios = [
            dict(previews.SCENARIOS["race"], **{previews.DAY_NIGHT: mode})
            for mode in ("Day", "Night")
        ]
        for result in previews.evaluate(self.exprs, scenarios):
            for screen in range(len(self.dash["Screens"])):
                image = self.compositor.render(screen, result)
                for point in points:
                    self.assertEqual(image.getpixel(point), (0, 0, 0), (screen, point))

    def test_layout_fills_1280x720_and_fits_the_grid_without_stretching(self):
        self.assertEqual((self.dash["BaseWidth"], self.dash["BaseHeight"]), (1280, 720))
        for screen in self.dash["Screens"]:
            for item in screen["Items"]:
                self.assertGreaterEqual(item["Left"], 0, item["Name"])
                self.assertGreaterEqual(item["Top"], 0, item["Name"])
                self.assertLessEqual(item["Left"] + item["Width"], 1280, item["Name"])
                self.assertLessEqual(item["Top"] + item["Height"], 720, item["Name"])
        results = previews.evaluate(self.exprs, [previews.SCENARIOS["race"]])[0]
        image = self.compositor.render(0, results)
        pixels = np.asarray(image)
        rows, cols = np.where(pixels.max(axis=2) > 24)
        self.assertGreaterEqual(int(cols.max() - cols.min() + 1), 1280 * 0.97)
        self.assertGreaterEqual(int(rows.max() - rows.min() + 1), 720 * 0.95)
        physical = Image.open(previews.PREVIEW_DIR / (previews.NAME + " preview - GRID Porsche 1920x720.png"))
        self.assertEqual(physical.size, (1920, 720))
        np.testing.assert_array_equal(np.asarray(physical.crop((320, 0, 1600, 720))), pixels)
        self.assertIsNone(physical.crop((0, 0, 320, 720)).getbbox())
        self.assertIsNone(physical.crop((1600, 0, 1920, 720)).getbbox())

    def test_original_center_stack_has_space_between_lower_side_panels(self):
        for screen in self.dash["Screens"]:
            items = {item["Name"]: item for item in screen["Items"]}

            def bounds(names):
                group = [items[name] for name in names]
                return (
                    min(item["Left"] for item in group),
                    min(item["Top"] for item in group),
                    max(item["Left"] + item["Width"] for item in group),
                    max(item["Top"] + item["Height"] for item in group),
                )

            speed = bounds(("spd0", "spd1", "spd2"))
            odometer = bounds(name for name in items if name.startswith("odo"))
            gear = bounds(("glens", "gsel"))
            tach = bounds(("tach", "tach_lbl"))
            with self.subTest(screen=screen["Name"]):
                self.assertLessEqual(speed[3] + 24, odometer[1])
                self.assertLessEqual(odometer[3] + 24, gear[1])
                self.assertLessEqual(gear[0], odometer[0])
                self.assertLessEqual(odometer[2], gear[2])
                self.assertAlmostEqual((gear[0] + gear[2]) / 2, 640, delta=2)
                self.assertAlmostEqual((speed[0] + speed[2]) / 2, 640, delta=16)
                self.assertLessEqual(odometer[3] + 24, tach[1])
                self.assertLessEqual(gear[2] + 12, tach[0])
                self.assertLessEqual(tach[1], gear[1])
                self.assertLessEqual(gear[3], tach[3])
                if "race_static" in items:
                    race = bounds(("race_static",))
                    self.assertLessEqual(race[2] + 12, gear[0])
                    self.assertLessEqual(race[1], gear[1])
                    self.assertLessEqual(gear[3], race[3])

    def test_odometer_uses_connector_total_miles_with_seven_digits_and_tenths(self):
        cases = [
            ({previews.ODO_KM: 390.1053696}, "00002424"),
            ({previews.ODO_KM: 0}, "00000000"),
            ({previews.ODO_KM: 0.1609344}, "00000001"),
            ({previews.ODO_KM: 242.449 * 1.609344}, "00002424"),
            ({previews.ODO_KM: 242.451 * 1.609344}, "00002425"),
            ({previews.ODO_KM: 242.499 * 1.609344}, "00002425"),
            ({previews.ODO_KM: 242.5 * 1.609344}, "00002425"),
            ({previews.ODO_KM: 1234567.8 * 1.609344}, "12345678"),
            ({previews.ODO_KM: 9999999.9 * 1.609344}, "99999999"),
            ({previews.ODO_KM: 99999999 * 1.609344}, "99999999"),
            ({previews.ODO_KM: "390.1053696"}, "00002424"),
            ({previews.ODO_KM: None}, "--------"),
            ({previews.ODO_KM: -1}, "--------"),
            ({previews.ODO_KM: "invalid"}, "--------"),
            ({previews.ODO_KM: " "}, "--------"),
            ({previews.ODO_KM: False}, "--------"),
            ({previews.CURRENT_GAME: "OtherGame"}, "--------"),
            ({"DataCorePlugin.GameRunning": False}, "--------"),
        ]
        for mode in ("Day", "Night"):
            for unit in ("MPH", "KMH"):
                base = dict(previews.SCENARIOS["metric"], **{
                    previews.DAY_NIGHT: mode, previews.GD + "SpeedLocalUnit": unit,
                    previews.GD + "SessionOdo": 999999999,
                    previews.UDP + "DistanceDrivenSessionKm": 999999999,
                    "S10OdometerPlugin.TotalMiles": 999999,
                })
                scenarios = [dict(base, **overrides) for overrides, _ in cases]
                for (_, expected), result in zip(cases, previews.evaluate(self.exprs, scenarios)):
                    for screen in self.dash["Screens"]:
                        items = {item["Name"]: item for item in screen["Items"]}
                        actual = [result[previews.image_binding(items["odo%d" % i])] for i in range(8)]
                        suffix = "_night" if mode == "Night" else ""
                        self.assertEqual(actual, ["od_" + ("dash" if c == "-" else c) + suffix for c in expected])
                        self.assertEqual(result[previews.image_binding(items["odo_dot"])], "odo_dot" + suffix)
                        self.assertNotIn("odo_km", items)
        self.assertTrue(all("S10OdometerPlugin." not in expr for expr in self.exprs))

    def test_odometer_follows_car_totals_without_pause_or_session_resets(self):
        cases = [
            ("mod_a", 100.1, {}, "00001001"),
            ("mod_a", 100.1, {"DataCorePlugin.GamePaused": True}, "00001001"),
            ("mod_a", 100.2, {previews.UDP + "DistanceDrivenSessionKm": 0}, "00001002"),
            ("mod_b", 7.3, {}, "00000073"),
            ("mod_a", 100.2, {}, "00001002"),
        ]
        scenarios = [dict(extra, **{previews.CURRENT_GAME: "AssettoCorsa",
                                  previews.GD + "CarId": car, previews.ODO_KM: miles * 1.609344})
                     for car, miles, extra, _ in cases]
        results = previews.evaluate(self.exprs, scenarios, sequence=True)
        items = {item["Name"]: item for item in self.dash["Screens"][0]["Items"]}
        for (_, _, _, expected), result in zip(cases, results):
            self.assertEqual([result[previews.image_binding(items["odo%d" % i])] for i in range(8)],
                             ["od_" + digit for digit in expected])
        dot = items["odo_dot"]
        last_whole, tenth = items["odo6"], items["odo7"]
        centers = [i["Left"] + i["Width"] / 2 for i in (last_whole, dot, tenth)]
        self.assertLess(centers[0], centers[1])
        self.assertLess(centers[1], centers[2])
        self.assertGreater(dot["Top"] + dot["Height"] / 2, tenth["Top"] + tenth["Height"] / 2)

    def test_turn_arrows_follow_left_right_and_hazard_telemetry(self):
        states = [(0, 0), (1, 0), (0, 0), (0, 1), (1, 1), (0, 0)]
        for mode in ("Day", "Night"):
            scenarios = [dict(previews.gamedata(TurnIndicatorLeft=left, TurnIndicatorRight=right),
                              **{previews.DAY_NIGHT: mode}) for left, right in states]
            for (left, right), result in zip(states, previews.evaluate(self.exprs, scenarios)):
                for screen in self.dash["Screens"]:
                    items = {item["Name"]: item for item in screen["Items"]}
                    side = "both" if left and right else ("l" if left else "r")
                    expected = ("arrows_" + side + "_small" + ("_night" if mode == "Night" else "")
                                if left or right else previews.BLANK)
                    self.assertEqual(result[previews.image_binding(items["turn_arrows"])], expected)

    def test_ac_connector_arrows_override_native_zero_and_preserve_blink_off(self):
        cases = [
            ({previews.UDP + "TurningLeftLights": True, previews.UDP + "TurningRightLights": False}, (1, 0)),
            ({previews.UDP + "TurningLeftLights": False, previews.UDP + "TurningRightLights": False,
              previews.CSP + "TurningLeftLights": 1, previews.GD + "TurnIndicatorLeft": 1}, (0, 0)),
            ({previews.UDP + "TurningLeftLights": False, previews.UDP + "TurningRightLights": True}, (0, 1)),
            ({previews.UDP + "TurningLeftLights": True, previews.UDP + "TurningRightLights": True}, (1, 1)),
            ({previews.UDP + "TurningLeftLights": None, previews.CSP + "TurningLeftLights": 1}, (1, 0)),
            ({previews.UDP + "TurningRightLights": -1, previews.CSP + "TurningRightLights": 1}, (0, 1)),
            ({previews.UDP + "TurningLeftLights": True, previews.CURRENT_GAME: "OtherGame"}, (0, 0)),
            ({previews.UDP + "HazardLights": True, previews.UDP + "TurningLeftLights": False,
              previews.UDP + "TurningRightLights": False}, (1, 1)),
            ({previews.UDP + "HazardLights": False, previews.CSP + "HazardLights": True}, (0, 0)),
            ({previews.CSP + "HazardLights": True}, (1, 1)),
            ({previews.UDP + "HazardLights": True, previews.CURRENT_GAME: "OtherGame"}, (0, 0)),
        ]
        scenarios = [dict({previews.CURRENT_GAME: "AssettoCorsa"}, **props) for props, _ in cases]
        for mode in ("Day", "Night"):
            results = previews.evaluate(self.exprs, [dict(s, **{previews.DAY_NIGHT: mode}) for s in scenarios])
            for (_, expected), result in zip(cases, results):
                for screen in self.dash["Screens"]:
                    items = {item["Name"]: item for item in screen["Items"]}
                    left, right = expected
                    side = "both" if left and right else ("l" if left else "r")
                    sprite = ("arrows_" + side + "_small" + ("_night" if mode == "Night" else "")
                              if left or right else previews.BLANK)
                    self.assertEqual(result[previews.image_binding(items["turn_arrows"])], sprite)

    def test_held_signals_and_hazards_repeat_small_medium_large_off(self):
        steps = [(0, "small"), (139, "small"), (140, "medium"), (279, "medium"),
                 (280, "large"), (419, "large"), (420, None), (699, None),
                 (700, "small"), (840, "medium"), (980, "large"), (1120, None)]
        cases = [
            ({previews.UDP + "TurningLeftLights": True}, "l"),
            ({previews.UDP + "TurningRightLights": True}, "r"),
            ({previews.UDP + "HazardLights": True, previews.UDP + "TurningLeftLights": False,
              previews.UDP + "TurningRightLights": False}, "both"),
            (previews.gamedata(TurnIndicatorLeft=1, TurnIndicatorRight=1), "both"),
        ]
        for props, side in cases:
            for mode in ("Day", "Night"):
                scenarios = [dict(props, **{previews.CURRENT_GAME: "AssettoCorsa",
                                           previews.ANIMATION_MS: 10000 + elapsed,
                                           previews.DAY_NIGHT: mode}) for elapsed, _ in steps]
                results = previews.evaluate(self.exprs, scenarios, sequence=True)
                for (_, stage), result in zip(steps, results):
                    expected = ("arrows_" + side + "_" + stage + ("_night" if mode == "Night" else "")
                                if stage else previews.BLANK)
                    for screen in self.dash["Screens"]:
                        item = next(item for item in screen["Items"] if item["Name"] == "turn_arrows")
                        self.assertEqual(result[previews.image_binding(item)], expected)

    def test_sequence_resets_on_cancel_direction_car_stop_and_clock_reset(self):
        base = {previews.CURRENT_GAME: "AssettoCorsa", previews.UDP + "TurningLeftLights": True}
        cases = [
            (100, {}, "l_small"), (240, {}, "l_medium"),
            (250, {previews.UDP + "TurningLeftLights": False}, None),
            (260, {}, "l_small"),
            (300, {previews.UDP + "HazardLights": True}, "both_small"),
            (440, {previews.UDP + "HazardLights": True, previews.DAY_NIGHT: "Night"}, "both_medium_night"),
            (450, {previews.UDP + "TurningLeftLights": False, previews.UDP + "TurningRightLights": True}, "r_small"),
            (460, {"DataCorePlugin.GameRunning": False}, None),
            (470, {}, "l_small"),
            (610, {previews.GD + "CarId": "another_mod"}, "l_small"),
            (750, {previews.GD + "CarId": "another_mod"}, "l_medium"),
            (500, {previews.GD + "CarId": "another_mod"}, "l_small"),
            (510, {previews.CURRENT_GAME: "OtherGame"}, None),
        ]
        scenarios = [dict(base, **props, **{previews.ANIMATION_MS: time}) for time, props, _ in cases]
        expr = next(previews.image_binding(item) for item in self.dash["Screens"][0]["Items"]
                    if item["Name"] == "turn_arrows")
        results = previews.evaluate([expr], scenarios, sequence=True)
        self.assertEqual([result[expr] for result in results],
                         ["arrows_" + expected if expected else previews.BLANK for _, _, expected in cases])

    def test_arrow_outline_is_compact_with_three_separate_nested_sizes(self):
        masks, bounds = [], []
        for stage in ("small", "medium", "large"):
            image = Image.open(io.BytesIO(self.images["arrows_l_" + stage])).convert("RGBA")
            canvas = Image.new("RGBA", image.size, (0, 0, 0, 255))
            canvas.alpha_composite(image)
            mask = np.asarray(canvas.convert("RGB")).max(axis=2) > 160
            rows, cols = np.where(mask)
            masks.append(mask)
            bounds.append((cols.min(), rows.min(), cols.max(), rows.max()))
        for smaller, larger in zip(bounds, bounds[1:]):
            self.assertGreater(smaller[0], larger[0])
            self.assertGreater(smaller[1], larger[1])
            self.assertLess(smaller[2], larger[2])
            self.assertLess(smaller[3], larger[3])
        for first, second in ((0, 1), (1, 2), (0, 2)):
            self.assertFalse(np.any(masks[first] & masks[second]))
        x0, y0, x1, y1 = bounds[-1]
        self.assertGreater((x1 - x0 + 1) / (y1 - y0 + 1), 0.85)
        self.assertLess((x1 - x0 + 1) / (y1 - y0 + 1), 1.1)

    def test_indicator_gifs_keep_other_displays_steady(self):
        item = next(i for i in self.dash["Screens"][0]["Items"] if i["Name"] == "turn_arrows")
        x, y, w, h = [int(item[k]) for k in ("Left", "Top", "Width", "Height")]
        for suffix in ("", " night"):
            path = previews.PREVIEW_DIR / (previews.NAME + " preview - sequential indicators" + suffix + ".gif")
            with Image.open(path) as gif:
                self.assertEqual(gif.size, (1280, 720))
                self.assertEqual(gif.n_frames, 12)
                self.assertEqual(gif.info["loop"], 0)
                frames, durations = [], []
                for index in range(gif.n_frames):
                    gif.seek(index)
                    durations.append(gif.info["duration"])
                    frames.append(np.array(gif.convert("RGB")))
                self.assertEqual(durations, [140, 140, 140, 280] * 3)
            reference = frames[0].copy()
            reference[y:y + h, x:x + w] = 0
            for index, frame in enumerate(frames):
                if index % 4:
                    self.assertFalse(np.array_equal(frame[y:y + h, x:x + w], frames[0][y:y + h, x:x + w]))
                outside = frame.copy()
                outside[y:y + h, x:x + w] = 0
                np.testing.assert_array_equal(reference, outside)

    def test_vehicle_status_sources_off_missing_and_night(self):
        cases = [
            (previews.VEHICLE_SCENARIO, ("03", "05", "on", "on", "02")),
            ({previews.CURRENT_GAME: "AssettoCorsa", previews.UDP + "ABSMode": 0,
              previews.UDP + "TCMode": 0, previews.UDP + "HeadlightsActive": False,
              previews.UDP + "FlashingLights": False, previews.UDP + "WiperMode": 0,
              previews.CSP + "WiperMode": 3, previews.CSP + "HeadlightsActive": 1,
              previews.GD + "ABSLevel": 6, previews.GD + "TCLevel": 8},
             ("00", "00", "off", "off", "00")),
            ({previews.CURRENT_GAME: "AssettoCorsa", previews.CSP + "AbsMode": 9,
              previews.CSP + "TractionControlMode": 12, previews.CSP + "HeadlightsActive": 0,
              previews.CSP + "FlashingLightsActive": 1, previews.CSP + "WiperMode": 4},
             ("09", "12", "on", "on", "04")),
            ({previews.CURRENT_GAME: "AssettoCorsa", previews.UDP + "HeadlightsActive": False,
              previews.UDP + "FlashingLights": True}, ("--", "--", "on", "unknown", "--")),
            ({}, ("--", "--", "unknown", "unknown", "--")),
            ({previews.CURRENT_GAME: "AssettoCorsa", previews.UDP + "ABSMode": -1,
              previews.GD + "ABSLevel": 4, previews.UDP + "WiperMode": "invalid"},
             ("04", "--", "unknown", "unknown", "--")),
            (dict(previews.VEHICLE_SCENARIO, **{previews.CURRENT_GAME: "OtherGame",
                                               previews.GD + "ABSLevel": 1, previews.GD + "TCLevel": 2}),
             ("01", "02", "unknown", "unknown", "--")),
        ]
        items = {item["Name"]: item for item in self.dash["Screens"][2]["Items"]}
        for mode in ("Day", "Night"):
            results = previews.evaluate(self.exprs, [dict(s, **{previews.DAY_NIGHT: mode}) for s, _ in cases])
            suffix = "_night" if mode == "Night" else ""
            for (_, (abs_level, tc, lights, state, speed)), result in zip(cases, results):
                for key, text in (("abs", abs_level), ("tc", tc), ("wiper", speed)):
                    actual = [result[previews.image_binding(items["vehicle_%s_%d" % (key, i)])] for i in (0, 1)]
                    self.assertEqual(actual, ["vs_" + ("dash" if c == "-" else c) + suffix for c in text])
                self.assertEqual(result[previews.image_binding(items["vehicle_lights"])], "vs_lights_" + lights + suffix)
                self.assertEqual(result[previews.image_binding(items["vehicle_wiper_state"])], "vs_state_" + state + suffix)

    def test_unavailable_status_uses_thin_dashes_without_overflow(self):
        for key in ("lights", "state"):
            for suffix in ("", "_night"):
                boxes = []
                for state in ("unknown", "off"):
                    image = Image.open(io.BytesIO(self.images["vs_%s_%s%s" % (key, state, suffix)]))
                    canvas = Image.new("RGBA", image.size, (0, 0, 0, 255))
                    canvas.alpha_composite(image.convert("RGBA"))
                    brightness = np.asarray(canvas.convert("RGB")).max(axis=2)
                    rows, cols = np.where(brightness > brightness.max() * 0.6)
                    boxes.append((cols.min(), rows.min(), cols.max(), rows.max()))
                unknown, off = boxes
                self.assertLessEqual(unknown[3] - unknown[1] + 1, (off[3] - off[1] + 1) / 2)
                self.assertLessEqual(unknown[2] - unknown[0], off[2] - off[0])
                self.assertGreaterEqual(unknown[1], off[1])
                self.assertLessEqual(unknown[3], off[3])

    def test_third_page_changes_only_lap_region_and_keeps_live_digits_above_ghosts(self):
        race = {item["Name"]: item for item in self.dash["Screens"][0]["Items"]}
        vehicle = {item["Name"]: item for item in self.dash["Screens"][2]["Items"]}
        for name in race.keys() & vehicle.keys():
            self.assertEqual(race[name], vehicle[name])
        self.assertFalse(any(name.startswith("lap") for name in vehicle))
        self.assertFalse(any(name.startswith("vehicle_") for name in race))
        static_index = list(vehicle).index("vehicle_static")
        self.assertTrue(all(static_index < list(vehicle).index(name) for name in vehicle
                            if name.startswith(("vehicle_abs_", "vehicle_tc_", "vehicle_wiper_", "tire_", "brake_"))))
        for mode in ("Day", "Night"):
            result = previews.evaluate(self.exprs, [dict(previews.VEHICLE_SCENARIO, **{previews.DAY_NIGHT: mode})])[0]
            a, b = (np.asarray(self.compositor.render(screen, result)) for screen in (0, 2))
            # Only the old lap-timer column (including its glow margin) may differ.
            a = a.copy()
            b = b.copy()
            a[508:715, :196] = b[508:715, :196] = 0
            np.testing.assert_array_equal(a, b)

    def test_simhub_name_and_all_screen_thumbnails(self):
        with zipfile.ZipFile(previews.PACKAGE) as package:
            stem = "1989 Chevrolet S10/1989 Chevrolet S10.djson"
            metadata = json.loads(package.read(stem + ".metadata"))
            self.assertEqual(metadata["Title"], "1989 Chevrolet S10")
            self.assertEqual(self.dash["Metadata"]["Title"], metadata["Title"])
            self.assertTrue(metadata["Description"].startswith("Version 1.0. "))
            self.assertEqual(self.dash["Metadata"]["Description"], metadata["Description"])
            self.assertEqual(metadata["ScreenCount"], 3)
            for index in range(3):
                self.assertEqual(Image.open(io.BytesIO(package.read(stem + ".%02d.png" % index))).size, (640, 360))


if __name__ == "__main__":
    unittest.main()
