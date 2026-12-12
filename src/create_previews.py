"""Render PNG previews of the S10 dashboard into preview/.

The previews are produced from the built "S10 Digital Dash.simhubdash": every
JavaScript Image binding in the .djson is executed with Node.js against sample
telemetry, and the images it selects are composited exactly the way SimHub
layers the dashboard items.
"""

import io
import json
import shutil
import subprocess
import zipfile
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parent.parent
PREVIEW_DIR = ROOT / "preview"
NAME = "S10 Digital Dash"
PACKAGE = ROOT / "dashboard" / (NAME + ".simhubdash")
GD = "DataCorePlugin.GameData."
BLANK = "blank"
DAY_NIGHT = "DataCorePlugin.DayNightMode"
ACTION_A = "__dash_action_A_count"
ANIMATION_MS = "__animation_time_ms"
CURRENT_GAME = "DataCorePlugin.CurrentGame"
UDP = "UDPConnectorDataPlugin."
CSP = "DataCorePlugin.GameRawData.CSP.Car."
ODO_KM = UDP + "DistanceDrivenTotalKm"

# Mimics SimHub's JavaScript environment: $prop() returns null for missing
# properties and TimeSpan values are converted with timespantoseconds().
HARNESS = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const isnull = (a, b) => (a === null || a === undefined ? b : a);
const format = (v) => String(v);
const timespantoseconds = (v) =>
  v && typeof v === 'object' && '__ts' in v ? v.__ts : (v === null || v === undefined ? null : Number(v));
const fns = input.expressions.map((e) => {
  try { return new Function('$prop', 'timespantoseconds', 'isnull', 'format', 'dashactioncount', 'root', 'Date', e); }
  catch (err) { return 'compile error: ' + err; }
});
const roots = fns.map(() => ({}));
const out = input.scenarios.map((props) => {
  const $prop = (n) => (Object.prototype.hasOwnProperty.call(props, n) ? props[n] : null);
  const dashactioncount = (name) => {
    if (name !== 'ActionA') throw new Error('Unexpected dash action: ' + name);
    return props.__dash_action_A_count || 0;
  };
  return fns.map((fn, index) => {
    if (typeof fn === 'string') return { error: fn };
    try {
      const root = input.sequence ? roots[index] : {};
      const time = props.__animation_time_ms || 0;
      let now = input.sequence ? time : 0;
      const clock = { now: () => now };
      const run = () => fn($prop, timespantoseconds, isnull, format, dashactioncount, root, clock);
      if (!input.sequence && time > 0) { run(); now = time; }
      const r = run();
      return r === undefined ? { error: 'returned undefined' } : r;
    } catch (err) { return { error: String(err) }; }
  });
});
process.stdout.write(JSON.stringify(out));
"""


def ts(seconds):
    """A TimeSpan property value (lap times) for the Node.js harness."""
    return {"__ts": seconds}


def gamedata(**values):
    return {GD + key: value for key, value in values.items()}


def corners(prefix, fl, fr, rl, rr):
    return {
        prefix + "FrontLeft": fl,
        prefix + "FrontRight": fr,
        prefix + "RearLeft": rl,
        prefix + "RearRight": rr,
    }


SCENARIOS = {
    "cruise": gamedata(
        SpeedLocal=55.4, SpeedLocalUnit="MPH", Rpms=2150, MaxRpm=6500, Gear="4",
        CarSettings_MaxGears=5, FuelPercent=72, TemperatureUnit="Fahrenheit",
        WaterTemperature=0, OilPressure=0, CarId="s10_cruise",
        TurnIndicatorLeft=1, TurnIndicatorRight=0,
        CurrentLapTime=ts(52.317), LastLapTime=ts(107.882), BestLapTime=ts(106.905),
        **corners("TyreTemperature", 151, 156, 143, 146),
        **corners("BrakeTemperature", 392, 401, 318, 322),
    ),
    "race": gamedata(
        SpeedLocal=112.3, SpeedLocalUnit="MPH", Rpms=6150, MaxRpm=6500, Gear="3",
        CarSettings_MaxGears=5, FuelPercent=31, TemperatureUnit="Fahrenheit",
        WaterTemperature=0, OilPressure=0, CarId="s10_race",
        Flag_Yellow=1,
        CurrentLapTime=ts(71.204), LastLapTime=ts(106.533), BestLapTime=ts(105.987),
        **corners("TyreTemperature", 196, 201, 188, 190),
        **corners("BrakeTemperature", 905, 918, 702, 698),
    ),
    "metric": gamedata(
        SpeedLocal=231.2, SpeedLocalUnit="KMH", Rpms=7800, MaxRpm=8500, Gear="6",
        CarSettings_MaxGears=6, FuelPercent=54, TemperatureUnit="Celsius",
        WaterTemperature=97, OilPressure=4.6, OilPressureUnit="Bar", CarId="s10_metric",
        Flag_Blue=1,
        CurrentLapTime=ts(33.871), LastLapTime=ts(104.112), BestLapTime=ts(103.640),
        **corners("TyreTemperature", 92, 95, 88, 90),
        **corners("BrakeTemperature", 540, 556, 431, 425),
    ),
}
for key, miles in (("cruise", 133611.4), ("race", 12417.8), ("metric", 28152.4)):
    SCENARIOS[key].update({CURRENT_GAME: "AssettoCorsa", ODO_KM: miles * 1.609344, ANIMATION_MS: 280})

VEHICLE_SCENARIO = dict(SCENARIOS["cruise"], **{
    CURRENT_GAME: "AssettoCorsa", UDP + "TurningLeftLights": False,
    UDP + "TurningRightLights": True, UDP + "ABSMode": 3, UDP + "TCMode": 5,
    UDP + "HeadlightsActive": True, UDP + "FlashingLights": False, UDP + "WiperMode": 2,
})

# (file name, screen index, scenario, night palette, optional physical display size)
PREVIEWS = [
    (NAME + " preview - race, yellow flag.png", 0, "race", False, None),
    (NAME + " preview - cruise 55 mph.png", 0, "cruise", False, None),
    (NAME + " preview - metric 231 kmh.png", 0, "metric", False, None),
    (NAME + " preview - cluster only screen.png", 1, "cruise", False, None),
    (NAME + " preview - night racing.png", 0, "race", True, None),
    (NAME + " preview - cluster only night.png", 1, "cruise", True, None),
    (NAME + " preview - GRID Porsche 1920x720.png", 0, "race", False, (1920, 720)),
    (NAME + " preview - GRID Porsche 1920x720 night.png", 0, "race", True, (1920, 720)),
    (NAME + " preview - vehicle status.png", 2, "vehicle", False, None),
    (NAME + " preview - vehicle status night.png", 2, "vehicle", True, None),
]


def image_binding(item):
    binding = (item.get("Bindings") or {}).get("Image")
    return binding["Formula"]["Expression"] if binding else None


def expressions(dash):
    """Unique Image binding expressions, in first-use order."""
    seen = {}
    for screen in dash["Screens"]:
        for item in screen["Items"]:
            expr = image_binding(item)
            if expr is not None and expr not in seen:
                seen[expr] = len(seen)
    return list(seen)


def evaluate(exprs, scenarios, *, sequence=False):
    """Run each expression against each scenario (a dict of SimHub property
    values) and return one {expression: result} dict per scenario.

    Snapshots start at activation and advance to ANIMATION_MS. With sequence=True,
    that time is an absolute test clock and each formula retains its own root.
    """
    node = shutil.which("node")
    if node is None:
        raise RuntimeError("Node.js is required to evaluate the dashboard bindings")
    payload = json.dumps({"expressions": exprs, "scenarios": scenarios, "sequence": sequence})
    proc = subprocess.run([node, "-e", HARNESS], input=payload, capture_output=True,
                          text=True, encoding="utf-8", check=False)
    if proc.returncode != 0:
        raise RuntimeError("Node.js harness failed:\n" + proc.stderr)
    return [dict(zip(exprs, results)) for results in json.loads(proc.stdout)]


class Compositor:
    def __init__(self, dash, images):
        self.dash = dash
        self.images = images
        self.cache = {}

    def sprite(self, name):
        if name not in self.cache:
            self.cache[name] = Image.open(io.BytesIO(self.images[name])).convert("RGBA")
        return self.cache[name]

    def render(self, screen_index, results):
        width, height = self.dash["BaseWidth"], self.dash["BaseHeight"]
        canvas = Image.new("RGBA", (width, height), (0, 0, 0, 255))
        for item in self.dash["Screens"][screen_index]["Items"]:
            expr = image_binding(item)
            name = results[expr] if expr is not None else item["Image"]
            if not isinstance(name, str):
                raise ValueError("Binding of %s returned %r" % (item["Name"], name))
            if name == BLANK or not item.get("Visible", True):
                continue
            sprite = self.sprite(name)
            if sprite.size != (int(item["Width"]), int(item["Height"])):
                sprite = sprite.resize((int(item["Width"]), int(item["Height"])), Image.LANCZOS)
            canvas.alpha_composite(sprite, dest=(int(item["Left"]), int(item["Top"])))
        return canvas.convert("RGB")


def render_scenarios(dash, images, jobs):
    """jobs: list of (screen index, scenario dict); returns RGB images."""
    scenarios = [scenario for _, scenario in jobs]
    results = evaluate(expressions(dash), scenarios)
    compositor = Compositor(dash, images)
    return [compositor.render(screen, res) for (screen, _), res in zip(jobs, results)]


def load_package(path=PACKAGE):
    with zipfile.ZipFile(path) as package:
        definitions = [name for name in package.namelist() if name.endswith(".djson")]
        if len(definitions) != 1:
            raise ValueError("Expected one dashboard definition in %s" % path)
        definition = definitions[0]
        dash = json.loads(package.read(definition).decode("utf-8-sig"))
        ressources = package.read(definition + ".ressources")
    with zipfile.ZipFile(io.BytesIO(ressources)) as archive:
        images = {Path(n).stem: archive.read(n) for n in archive.namelist()}
    return dash, images


def indicator_animation(dash, images, night=False):
    scenarios, durations = [], []
    for index, (left, right, hazards) in enumerate(((True, False, False), (False, True, False), (False, False, True))):
        for elapsed, duration in ((0, 140), (140, 140), (280, 140), (420, 280)):
            scenarios.append(dict(SCENARIOS["cruise"], **{
                CURRENT_GAME: "AssettoCorsa", UDP + "TurningLeftLights": left,
                UDP + "TurningRightLights": right, UDP + "HazardLights": hazards,
                ANIMATION_MS: index * 700 + elapsed, DAY_NIGHT: "Night" if night else "Day",
            }))
            durations.append(duration)
    compositor = Compositor(dash, images)
    frames = [compositor.render(0, result)
              for result in evaluate(expressions(dash), scenarios, sequence=True)]
    return frames, durations


def main():
    if not PACKAGE.is_file():
        raise FileNotFoundError("Build the dashboard first: %s not found" % PACKAGE)
    dash, images = load_package()
    scenarios = dict(SCENARIOS, vehicle=VEHICLE_SCENARIO)
    jobs = [(screen, dict(scenarios[scenario], **{DAY_NIGHT: "Night" if night else "Day"}))
            for _, screen, scenario, night, _ in PREVIEWS]
    PREVIEW_DIR.mkdir(exist_ok=True)
    for (filename, _, _, _, display_size), image in zip(PREVIEWS, render_scenarios(dash, images, jobs)):
        if display_size is not None:
            if image.width > display_size[0] or image.height > display_size[1]:
                raise ValueError("Dashboard does not fit the physical display")
            display = Image.new("RGB", display_size, (0, 0, 0))
            display.paste(image, ((display.width - image.width) // 2, (display.height - image.height) // 2))
            image = display
        path = PREVIEW_DIR / filename
        image.save(path, optimize=True)
        print("Wrote", path.relative_to(ROOT), image.size)
    for night in (False, True):
        frames, durations = indicator_animation(dash, images, night)
        path = PREVIEW_DIR / (NAME + " preview - sequential indicators" + (" night" if night else "") + ".gif")
        # One palette prevents stationary gauges flickering as the arrow colors change.
        palette = frames[0].quantize(colors=256)
        gif_frames = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
        gif_frames[0].save(path, save_all=True, append_images=gif_frames[1:], duration=durations,
                          loop=0, disposal=2, optimize=True)
        print("Wrote", path.relative_to(ROOT), frames[0].size, "(left, right, hazards)")


if __name__ == "__main__":
    main()
