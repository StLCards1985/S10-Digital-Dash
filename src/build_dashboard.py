"""Build the importable SimHub dashboard for the 1989 Chevrolet S10 digital dash.

Run python -m src.render_artwork first. This script reads artwork/manifest.json
and writes dashboard/S10 Digital Dash.simhubdash.

Every lit element of the display is a pre-rendered sprite. Each dashboard item
is an ImageItem whose JavaScript Image binding returns the sprite to show (or
"blank"), so the dash needs no fonts and looks identical on every display.
"""

import hashlib
import io
import json
import random
import re
import zipfile
from pathlib import Path

from PIL import Image

from . import create_previews


ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "artwork"
NAME = "S10 Digital Dash"
PACKAGE = ROOT / "dashboard" / (NAME + ".simhubdash")
TITLE = "1989 Chevrolet S10"
AUTHOR = "GibsonITSolutions"
SIMHUB_VERSION = "9.2.8"
DASH_ID = "c01e9d60-75cc-4bc3-91f7-39660e1f86e0"
SCREENS = [
    # (name, id, lower-left panel)
    ("S10 Cluster + Race Data", "592bdcf8-16b2-45ef-b4cf-6f7a00f4bd46", "race"),
    ("S10 Instrument Cluster", "3562b8a5-c917-4aa3-8ef2-d8c90c277f79", "none"),
    ("S10 Cluster + Vehicle Status", "5e72e32d-a966-4205-bcb2-4f497df9a1bd", "vehicle"),
]
DESCRIPTION = (
    "Version 1.0. Replica of the 1989 Chevrolet S10 vacuum-fluorescent digital instrument cluster, "
    "without the plastic trim. Screen 1: cluster plus lap times, tire and brake "
    "temperatures. Screen 2: cluster only. Screen 3: ABS, TC, headlights and wipers "
    "in place of lap timers. AC Extended Controls signals use UDPConnector/CSP telemetry. "
    "Battery voltage is simulated from engine "
    "RPM, as are coolant temperature and oil pressure when the sim does not report "
    "them (Assetto Corsa). The odometer shows CSP's recorded per-car total miles "
    "through UDPConnector, with seven integer digits and tenths (0000242.4). "
    "No S10Odometer plugin is required; missing data displays dashes. "
    "Other units follow SimHub's speed and temperature settings. Pure-black backgrounds and a "
    "1280x720 layout for the GRID Porsche 911 GT3 Cup 1920x720 display. "
    "Low-glare night palette: Toggle day/night brightness mode or Dash action A. "
    "All artwork is pre-rendered; no fonts need to be installed."
)
IMAGE_ITEM = "SimHub.Plugins.OutputPlugins.GraphicalDash.Models.ImageItem, SimHub.Plugins"
BLANK = create_previews.BLANK
GD = create_previews.GD


# --- JavaScript bindings -----------------------------------------------------
# "@P:Name@" expands to $prop('DataCorePlugin.GameData.Name'); "@KEY@" tokens
# are filled from keyword arguments. Plain ES5 only (SimHub runs Jint).

def js(template, **values):
    out = re.sub(r"@P:(\w+)@", lambda m: "$prop('%s%s')" % (GD, m.group(1)), template)
    for key, value in values.items():
        out = out.replace("@%s@" % key, str(value))
    if "@" in out:
        raise ValueError("Unfilled placeholder in:\n" + out)
    return out.strip()


METRIC = "var metric = String(@P:SpeedLocalUnit@ || 'MPH').toUpperCase().charAt(0) != 'M';\n"
TEMP_UNIT = "var tu = String(@P:TemperatureUnit@ || 'C').toUpperCase().charAt(0);\n"
ENGINE = """
var rpm = Number(@P:Rpms@) || 0;
var mx = Number(@P:MaxRpm@) || 0;
if (mx <= 0) mx = 6000;
var on = rpm > 50;
var ld = Math.max(0, Math.min(1, rpm / mx));
"""
# 12-bar horn gauges: 8 bars from lo to mid (middle label row), 4 from mid to top.
BARS = """
var n = v <= mid ? Math.ceil(8 * (v - lo) / (mid - lo)) : 8 + Math.ceil(4 * (v - mid) / (top - mid));
n = Math.max(0, Math.min(12, n));
return n > 0 ? 'g_@KEY@_' + n : 'blank';
"""

FUEL = """
var v = Number(@P:FuelPercent@) || 0;
var lo = 0, mid = 50, top = 100;
""" + BARS

# Simulated charging system: ~13.6 V at idle, 14.0-14.4 V under load, 12.4 V off.
BATTERY = ENGINE + """
var v = on ? 13.5 + 0.9 * ld : 12.4;
var lo = 10, mid = 14, top = 18;
""" + BARS

COOLANT = ENGINE + TEMP_UNIT + """
var f = tu == 'F';
var v = Number(@P:WaterTemperature@) || 0;
if (tu == 'K' && v > 0) v -= 273.15;
if (!(v > 0)) {
  v = on ? 195 + 20 * ld * ld : 180;
  if (!f) v = (v - 32) * 5 / 9;
}
var lo = f ? 100 : 40, mid = f ? 200 : 95, top = f ? 260 : 125;
""" + BARS

OIL = ENGINE + METRIC + """
var p = Number(@P:OilPressure@) || 0;
var pu = String(@P:OilPressureUnit@ || 'PSI').toUpperCase();
if (p > 0) {
  if (pu.indexOf('BAR') == 0) p *= 14.5038;
  else if (pu.indexOf('KPA') == 0) p *= 0.145038;
} else {
  p = on ? Math.min(80, 12 + 55 * ld) : 0;
}
var v = metric ? p * 6.894757 : p;
var lo = 0, mid = metric ? 275 : 40, top = metric ? 550 : 80;
""" + BARS

COOLANT_LABELS = TEMP_UNIT + "return tu == 'F' ? 'lbl_cool_F' : 'lbl_cool_C';"
OIL_LABELS = METRIC + "return metric ? 'lbl_oil_KPA' : 'lbl_oil_PSI';"

# Tach full scale = smallest printed scale that covers the car's max RPM.
TACH_SCALE = """
var mx = Number(@P:MaxRpm@) || 0;
var sc = [6000, 7200, 8400, 9000, 9600, 12000, 18000, 24000];
var fs = 24000;
for (var i = 0; i < sc.length; i++) { if (sc[i] >= mx) { fs = sc[i]; break; } }
"""
TACH = TACH_SCALE + """
var n = Math.max(0, Math.min(24, Math.round((Number(@P:Rpms@) || 0) / fs * 24)));
return n > 0 ? 'tach_' + n : 'blank';
"""
TACH_LABELS = TACH_SCALE + "return 'tl_' + fs;"

SPEED = "var v = Math.min(999, Math.round(Math.abs(Number(@P:SpeedLocal@) || 0)));\n"
SPEED_DIGITS = [
    SPEED + "return v >= 100 ? 'sd_' + (Math.floor(v / 100) % 10) : 'blank';",
    SPEED + "return v >= 10 ? 'sd_' + (Math.floor(v / 10) % 10) : 'blank';",
    SPEED + "return 'sd_' + (v % 10);",
]
SPEED_UNIT = METRIC + "return metric ? 'spd_kmh' : 'spd_mph';"
CONTROL_HELPERS = """
var ac = $prop('DataCorePlugin.CurrentGame') == 'AssettoCorsa';
var number = function (path) {
  var v = $prop(path);
  if (v == null || v === '' || !isFinite(Number(v)) || Number(v) < 0) return null;
  return Number(v);
};
var first = function (paths) {
  for (var i = 0; i < paths.length; i++) {
    var v = number(paths[i]);
    if (v !== null) return v;
  }
  return null;
};
"""


def control_value(udp_field, csp_field, native_field=None):
    """Prefer the connector in AC; an explicit off/zero must not fall through."""
    paths = [create_previews.UDP + udp_field, create_previews.CSP + csp_field]
    native = "number(%s)" % json.dumps(GD + native_field) if native_field else "null"
    return "var v = ac ? first(%s) : null;\nif (v === null) v = %s;\n" % (json.dumps(paths), native)


def control_digit(kind, cell):
    field, csp, native = {
        "abs": ("ABSMode", "AbsMode", "ABSLevel"),
        "tc": ("TCMode", "TractionControlMode", "TCLevel"),
        "wiper": ("WiperMode", "WiperMode", None),
    }[kind]
    body = CONTROL_HELPERS + control_value(field, csp, native)
    body += """
if (v === null || v > 99) return 'vs_dash';
v = Math.floor(v);
return 'vs_' + (@DIGIT@);
"""
    return js(body, DIGIT="Math.floor(v / 10)" if cell == 0 else "v % 10")


WIPER_STATE = CONTROL_HELPERS + control_value("WiperMode", "WiperMode") + """
return v === null || v > 99 ? 'vs_state_unknown' : (v > 0 ? 'vs_state_on' : 'vs_state_off');
"""

HEADLIGHT_STATE = CONTROL_HELPERS + """
var lights = null;
if (ac) {
  var sources = [
    ['UDPConnectorDataPlugin.HeadlightsActive', 'UDPConnectorDataPlugin.FlashingLights'],
    ['DataCorePlugin.GameRawData.CSP.Car.HeadlightsActive', 'DataCorePlugin.GameRawData.CSP.Car.FlashingLightsActive']
  ];
  for (var i = 0; i < sources.length; i++) {
    var steady = number(sources[i][0]), flash = number(sources[i][1]);
    if (steady > 0 || flash > 0) { lights = true; break; }
    if (steady !== null) { lights = false; break; }
  }
}
return lights === null ? 'vs_lights_unknown' : (lights ? 'vs_lights_on' : 'vs_lights_off');
"""

# CSP owns the persistent per-car total; the connector exports kilometres, never miles.
ODO = """
var km = $prop('UDPConnectorDataPlugin.DistanceDrivenTotalKm');
var running = $prop('DataCorePlugin.GameRunning');
if ($prop('DataCorePlugin.CurrentGame') != 'AssettoCorsa' ||
    running === false || running === 0 ||
    (typeof km != 'number' && typeof km != 'string') ||
    String(km).trim() === '' || !isFinite(Number(km)) || Number(km) < 0)
  return 'od_dash';
var t = Math.min(99999999, Math.round(Number(km) / 1.609344 * 10));
"""

GEAR = """
var g = String(@P:Gear@ || 'N').toUpperCase();
var k = parseInt(g, 10);
var n = Number(@P:CarSettings_MaxGears@) || 0;
if (n <= 0) n = 6;
if (k > n) n = k;
n = Math.max(4, Math.min(8, n));
"""
GEAR_LENS = GEAR + "return 'glens_' + n;"
GEAR_POINTER = GEAR + """
var i = g == 'R' ? 0 : (k > 0 ? 1 + Math.min(k, n) : 1);
return 'gsel_' + n + '_' + i;
"""

FLAGS = ["Checkered", "Red", "Black", "Orange", "Yellow", "Blue", "White", "Green"]   # priority order
FLAG = "".join("if ((Number(@P:Flag_%s@) || 0) > 0) return 'flag_%s';\n" % (f, f.lower()) for f in FLAGS) \
    + "return 'blank';"

LAP_FIELDS = ["CurrentLapTime", "LastLapTime", "BestLapTime"]
LAP = """
var x = @P:@FIELD@@;
if (x == null) return 'rt_dash';
var t = Number(timespantoseconds(x)) || 0;
if (!(t > 0)) return 'rt_dash';
var ms = Math.min(599999, Math.floor(t * 1000 + 0.5));
var m = Math.floor(ms / 60000), s = Math.floor(ms / 1000) % 60, f = ms % 1000;
return 'rt_' + (@DIGIT@);
"""
# m:ss.sss -> one expression per digit cell
LAP_DIGITS = ["m", "Math.floor(s / 10)", "s % 10", "Math.floor(f / 100)",
              "Math.floor(f / 10) % 10", "f % 10"]

CORNERS = {"fl": "FrontLeft", "fr": "FrontRight", "rl": "RearLeft", "rr": "RearRight"}
TEMP_VALUE = TEMP_UNIT + """
var t = Number(@P:@FIELD@@) || 0;
if (tu == 'K') t -= 273.15;
if (!(t > 0)) return 'rs_dash';
var v = Math.min(@MAX@, Math.round(t));
"""
TEMP_UNIT_IMAGE = TEMP_UNIT + "return tu == 'F' ? 'ru_F' : 'ru_C';"

NIGHT_MODE = """
var globalNight = String($prop('DataCorePlugin.DayNightMode') || 'Day').toUpperCase() == 'NIGHT';
var localNight = (Number(dashactioncount('ActionA')) || 0) % 2 != 0;
var night = globalNight != localNight;
"""


def palette_binding(expression, default_image):
    body = expression if expression is not None else "return %s;" % json.dumps(default_image)
    return ("var image = (function () {\n%s\n})();\n%s\n"
            "return image == 'blank' ? image : image + (night ? '_night' : '');"
            % (body, NIGHT_MODE.strip()))


def lap_cell(field, cell):
    # Expand the nested @P:@FIELD@@ token before the generic expansion.
    return js(LAP.replace("@P:@FIELD@@", "@P:%s@" % field), DIGIT=LAP_DIGITS[cell])


def temp_cell(field, digits, cell):
    place = 10 ** (digits - 1 - cell)
    body = TEMP_VALUE.replace("@P:@FIELD@@", "@P:%s@" % field)
    if cell < digits - 1:
        body += "return v >= @PV@ ? 'rs_' + (Math.floor(v / @PV@) % 10) : 'blank';"
    else:
        body += "return 'rs_' + (v % 10);"
    return js(body, MAX=10 ** digits - 1, PV=place)


def odo_cell(cell):
    place = 10 ** (7 - cell)
    tail = "return 'od_' + (Math.floor(t / @PV@) % 10);"
    return js(ODO + tail, PV=place)


def turn_arrows():
    body = CONTROL_HELPERS
    for key, field, native in (
        ("left", "TurningLeftLights", "TurnIndicatorLeft"),
        ("right", "TurningRightLights", "TurnIndicatorRight"),
        ("hazards", "HazardLights", None),
    ):
        body += control_value(field, field, native) + "var %s = v;\n" % key
    return (body + """
var mode = hazards > 0 ? 3 : ((left > 0 ? 1 : 0) + (right > 0 ? 2 : 0));
if (!mode || number('DataCorePlugin.GameRunning') === 0) {
  root.s10Turn = null;
  return 'blank';
}
var now = Date.now();
var context = String($prop('DataCorePlugin.CurrentGame') || '') + '\\n' + String(@P:CarId@ || '');
var state = root.s10Turn;
if (!state || state.mode !== mode || state.context !== context || now < state.start) {
  state = root.s10Turn = {mode: mode, context: context, start: now};
}
var elapsed = (now - state.start) % 700;
if (elapsed >= 420) return 'blank';
var stage = ['small', 'medium', 'large'][Math.floor(elapsed / 140)];
return 'arrows_' + (mode === 3 ? 'both' : (mode === 1 ? 'l' : 'r')) + '_' + stage;
""").strip()


def slot_binding(slot):
    """Return (expression or None, minimum refresh interval in ms) for a slot."""
    m = re.fullmatch(r"vehicle_(abs|tc|wiper)_(\d)", slot)
    if m:
        return control_digit(m.group(1), int(m.group(2))), 50
    m = re.fullmatch(r"spd(\d)", slot)
    if m:
        return js(SPEED_DIGITS[int(m.group(1))]), 50
    m = re.fullmatch(r"odo(\d)", slot)
    if m:
        return odo_cell(int(m.group(1))), 250
    m = re.fullmatch(r"lap(\d)_(\d)", slot)
    if m:
        row, cell = int(m.group(1)), int(m.group(2))
        return lap_cell(LAP_FIELDS[row], cell), (50 if row == 0 else 500)
    m = re.fullmatch(r"(tire|brake)_(fl|fr|rl|rr)_(\d)", slot)
    if m:
        kind, corner, cell = m.group(1), m.group(2), int(m.group(3))
        prefix = "TyreTemperature" if kind == "tire" else "BrakeTemperature"
        digits = 3 if kind == "tire" else 4
        return temp_cell(prefix + CORNERS[corner], digits, cell), (500 if kind == "tire" else 250)
    fixed = {
        "bg": (None, 0),
        "race_static": (None, 0),
        "vehicle_static": (None, 0),
        "odo_dot": (None, 0),
        "vehicle_lights": (HEADLIGHT_STATE.strip(), 50),
        "vehicle_wiper_state": (WIPER_STATE.strip(), 50),
        "glens": (js(GEAR_LENS), 1000),
        "gsel": (js(GEAR_POINTER), 100),
        "fuel": (js(FUEL, KEY="fuel"), 250),
        "batt": (js(BATTERY, KEY="batt"), 100),
        "cool": (js(COOLANT, KEY="cool"), 100),
        "oil": (js(OIL, KEY="oil"), 100),
        "cool_lbl": (js(COOLANT_LABELS), 1000),
        "oil_lbl": (js(OIL_LABELS), 1000),
        "tach": (js(TACH), 33),
        "tach_lbl": (js(TACH_LABELS), 1000),
        "spd_unit": (js(SPEED_UNIT), 1000),
        "turn_arrows": (js(turn_arrows()), 33),
        "flag": (js(FLAG), 250),
        "tire_unit": (js(TEMP_UNIT_IMAGE), 1000),
        "brake_unit": (js(TEMP_UNIT_IMAGE), 1000),
    }
    if slot not in fixed:
        raise KeyError("No binding defined for slot %r" % slot)
    return fixed[slot]


def is_race_slot(slot):
    return slot == "race_static" or re.match(r"(lap\d|tire|brake)_", slot) is not None


def include_slot(slot, panel):
    if slot.startswith("vehicle_"):
        return panel == "vehicle"
    if slot == "race_static" or slot.startswith("lap"):
        return panel == "race"
    return panel != "none" or not is_race_slot(slot)


# --- dashboard model ---------------------------------------------------------

def image_item(slot, info, expression, refresh):
    item = {
        "$type": IMAGE_ITEM,
        "Image": BLANK if expression else info["images"][0],
        "AutoSize": False,
        "BackgroundColor": "#00FFFFFF",
        "Height": float(info["h"]),
        "Left": float(info["x"]),
        "Top": float(info["y"]),
        "Visible": True,
        "Width": float(info["w"]),
        "Name": slot,
        "RenderingSkip": 0,
        "MinimumRefreshIntervalMS": float(refresh),
    }
    if expression:
        item["Bindings"] = {
            "Image": {
                "Formula": {"JSExt": 3, "Interpreter": 1, "Expression": expression},
                "Mode": 2,
                "TargetPropertyName": "Image",
            }
        }
    return item


def screen(name, screen_id, items):
    return {
        "RenderingSkip": 0,
        "Name": name,
        "InGameScreen": True,
        "IdleScreen": True,
        "PitScreen": False,
        "ScreenId": screen_id,
        "AllowOverlays": True,
        "IsForegroundLayer": False,
        "IsOverlayLayer": False,
        "OverlayTriggerExpression": {"Expression": ""},
        "ScreenEnabledExpression": {"Expression": ""},
        "OverlayMaxDuration": 0,
        "OverlayMinDuration": 0,
        "IsBackgroundLayer": False,
        "BackgroundColor": "#FF000000",
        "MinimumRefreshIntervalMS": 0.0,
        "Items": items,
    }


def blank_png():
    buffer = io.BytesIO()
    Image.new("RGBA", (1, 1), (0, 0, 0, 0)).save(buffer, "PNG")
    return buffer.getvalue()


def load_artwork():
    manifest = json.loads((ART / "manifest.json").read_text(encoding="utf-8"))
    images = {name: (ART / info["file"]).read_bytes() for name, info in manifest["images"].items()}
    images[BLANK] = blank_png()
    lowered = {}
    for name in images:
        if name.lower() in lowered:
            raise ValueError("Image names differ only by case: %s / %s" % (name, lowered[name.lower()]))
        lowered[name.lower()] = name
    for slot, info in manifest["slots"].items():
        for name in info["images"]:
            size = Image.open(io.BytesIO(images[name])).size
            if size != (info["w"], info["h"]):
                raise ValueError("%s: image %s is %s, slot is %dx%d" % (slot, name, size, info["w"], info["h"]))
    return manifest, images


def image_entry(name, data):
    width, height = Image.open(io.BytesIO(data)).size
    return {
        "Name": name,
        "Extension": ".png",
        "Modified": False,
        "Optimized": True,
        "Width": width,
        "Height": height,
        "Length": len(data),
        "MD5": hashlib.md5(data).hexdigest(),
    }


def build_dashboard(manifest, images):
    width, height = manifest["canvas"]
    items = []
    for slot, info in manifest["slots"].items():
        expression, refresh = slot_binding(slot)
        expression = palette_binding(expression, info["images"][0])
        # Static legends and slow telemetry must change palette promptly, too.
        refresh = min(refresh or 100, 100)
        items.append((slot, image_item(slot, info, expression, refresh)))
    screens = [
        screen(name, screen_id, [item for slot, item in items if include_slot(slot, panel)])
        for name, screen_id, panel in SCREENS
    ]
    metadata = {
        "SimHubVersion": SIMHUB_VERSION,
        "Category": None,
        "Title": TITLE,
        "Description": DESCRIPTION,
        "Author": AUTHOR,
        "ScreenCount": float(len(screens)),
        "InGameScreensIndexs": list(range(len(screens))),
        "IdleScreensIndexs": list(range(len(screens))),
        "MainPreviewIndex": 0,
        "IsOverlay": False,
        "Width": float(width),
        "Height": float(height),
        "OverlaySizeWarning": False,
        "MetadataVersion": 2.0,
        "EnableOnDashboardMessaging": True,
        "PitScreensIndexs": [],
    }
    dashboard = {
        "Variables": {"DashboardVariables": []},
        "DashboardDebugManager": {
            "WindowPositionSettings": {
                "IsFullScreen": False,
                "Position": "100,100,%d,%d" % (width, height),
                "TopMost": False,
                "AllowTransparency": False,
                "CloseOnMonitorLoss": False,
                "NoWindowActivate": False,
            }
        },
        "Version": 2,
        "Id": DASH_ID,
        "BaseHeight": height,
        "BaseWidth": width,
        "BackgroundColor": "#FF000000",
        "Screens": screens,
        "SnapToGrid": False,
        "HideLabels": True,
        "ShowForeground": True,
        "ForegroundOpacity": 100.0,
        "ShowBackground": True,
        "BackgroundOpacity": 100.0,
        "ShowBoundingRectangles": False,
        "GridSize": 10,
        "Images": [image_entry(name, data) for name, data in sorted(images.items())],
        "Metadata": metadata,
        "ShowOnScreenControls": True,
        "IsOverlay": False,
        "EnableClickThroughOverlay": True,
        "EnableOnDashboardMessaging": True,
    }
    return dashboard, metadata


# --- validation ----------------------------------------------------------------

def random_scenarios(count, seed=1989):
    rng = random.Random(seed)
    ts = create_previews.ts
    choices = {
        "SpeedLocal": [None, 0, 0.4, 9.6, 10, 99.5, 100, 199, 200, 555, 999, 1200, -5, "rnd:0:400"],
        "SpeedLocalUnit": [None, "MPH", "KMH", "Mph", "kmh", "Knots"],
        "Rpms": [None, 0, 30, 51, 800, "rnd:0:30000"],
        "MaxRpm": [None, 0, 5000, 6000, 6001, 7200, 8000, 9000, 9600, 9601, 12000, 15000, 18500,
                   24000, 30000, "rnd:0:26000"],
        "Gear": [None, "", "N", "R", "P", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10"],
        "CarSettings_MaxGears": [None, 0, 1, 3, 4, 5, 6, 7, 8, 9, 12],
        "FuelPercent": [None, 0, 0.1, 49.9, 50, 50.1, 99.9, 100, 120, -3, "rnd:0:100"],
        "TemperatureUnit": [None, "Celsius", "Fahrenheit", "Farenheit", "Kelvin", "C", "F"],
        "WaterTemperature": [None, 0, 20, 90, 200, 300, 400, 373, "rnd:0:400"],
        "OilPressure": [None, 0, 2.5, 4.5, 60, 450, 1000, "rnd:0:900"],
        "OilPressureUnit": [None, "Bar", "PSI", "kPa", "Psi"],
        "CarId": ["car_a", "car_b"],
        "TurnIndicatorLeft": [None, 0, 1],
        "TurnIndicatorRight": [None, 0, 1],
        "ABSLevel": [None, -1, 0, "rnd:0:99"],
        "TCLevel": [None, -1, 0, "rnd:0:99"],
        "CurrentLapTime": [None, ts(0), ts(0.001), ts(59.9996), ts(83.456), ts(599.9999), ts(1234.5)],
        "LastLapTime": [None, ts(0), ts(61.0), ts(105.4321)],
        "BestLapTime": [None, ts(0), ts(9.999), ts(359.0)],
    }
    for flag in FLAGS:
        choices["Flag_" + flag] = [None, 0, 0, 0, 1]
    for corner in CORNERS.values():
        choices["TyreTemperature" + corner] = [None, 0, -10, 0.4, 85.6, 999.6, 1500, "rnd:0:400"]
        choices["BrakeTemperature" + corner] = [None, 0, 450, 9999.7, 12000, "rnd:0:1200"]
    scenarios = []
    for _ in range(count):
        scenario = {}
        for key, options in choices.items():
            value = rng.choice(options)
            if isinstance(value, str) and value.startswith("rnd:"):
                _, lo, hi = value.split(":")
                value = rng.uniform(float(lo), float(hi))
            if value is not None:
                scenario[GD + key] = value
        scenario[create_previews.ODO_KM] = rng.choice([None, 0, -1, "", "invalid", False, rng.uniform(0, 20000000)])
        scenario[create_previews.CURRENT_GAME] = rng.choice(["AssettoCorsa", "OtherGame"])
        scenario[create_previews.ANIMATION_MS] = rng.randrange(1400)
        for prefix in (create_previews.UDP, create_previews.CSP):
            for field in ("TurningLeftLights", "TurningRightLights", "HazardLights", "HeadlightsActive",
                          "FlashingLights" if prefix == create_previews.UDP else "FlashingLightsActive"):
                scenario[prefix + field] = rng.choice([None, False, True, 0, 1, -1])
            for field in (("ABSMode", "TCMode", "WiperMode") if prefix == create_previews.UDP
                          else ("AbsMode", "TractionControlMode", "WiperMode")):
                scenario[prefix + field] = rng.choice([None, -1, 0, rng.randrange(100)])
        scenarios.append(scenario)
    return scenarios


def validate(dash, images):
    names = {entry["Name"] for entry in dash["Images"]}
    if names != set(images):
        raise ValueError("Images list does not match the ressources")
    for screen_data in dash["Screens"]:
        for item in screen_data["Items"]:
            if item["Image"] not in names:
                raise ValueError("%s: unknown default image %s" % (item["Name"], item["Image"]))
    exprs = create_previews.expressions(dash)
    day_scenarios = [{}] + list(create_previews.SCENARIOS.values()) + random_scenarios(3000)
    scenarios = day_scenarios + [
        dict(scenario, **{create_previews.DAY_NIGHT: "Night"}) for scenario in day_scenarios
    ]
    reached = set()
    for results in create_previews.evaluate(exprs, scenarios):
        for expr, value in results.items():
            if not isinstance(value, str) or value not in names:
                raise ValueError("Binding returned %r:\n%s" % (value, expr))
            reached.add(value)
    static = {item["Image"] for s in dash["Screens"] for item in s["Items"] if "Bindings" not in item}
    unused = sorted(names - reached - static)
    # The simulated battery only spans part of its scale; anything else unused
    # means a sprite name the bindings never produce.
    unexpected = [name for name in unused if not name.startswith("g_batt_")]
    if unexpected:
        raise ValueError("Images never selected by any binding: %s" % unexpected)
    if unused:
        print("Note: simulated battery never lights", ", ".join(unused))
    return len(exprs), len(scenarios)


# --- packaging -----------------------------------------------------------------

def zip_bytes(entries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries:
            archive.writestr(name, data)
    return buffer.getvalue()


def png_bytes(image):
    buffer = io.BytesIO()
    image.save(buffer, "PNG", optimize=True)
    return buffer.getvalue()


def main():
    manifest, images = load_artwork()
    dash, metadata = build_dashboard(manifest, images)
    expression_count, scenario_count = validate(dash, images)
    print("Validated %d bindings against %d telemetry scenarios" % (expression_count, scenario_count))

    # SimHub's dashboard list thumbnails: full-size main preview + one per screen.
    race = create_previews.SCENARIOS["race"]
    cruise = create_previews.SCENARIOS["cruise"]
    screen_previews = create_previews.render_scenarios(
        dash, images, [(0, race), (1, cruise), (2, create_previews.VEHICLE_SCENARIO)])
    thumb = (640, 360)

    folder = TITLE + "/" + TITLE + ".djson"
    entries = [
        (folder, json.dumps(dash, indent=2, ensure_ascii=False).encode("utf-8")),
        (folder + ".metadata", json.dumps(metadata, indent=2, ensure_ascii=False).encode("utf-8")),
        (folder + ".carclasses", b"[]"),
        (folder + ".png", png_bytes(screen_previews[0])),
        (folder + ".ressources", zip_bytes((name + ".png", data) for name, data in sorted(images.items()))),
    ]
    entries.extend((folder + ".%02d.png" % i, png_bytes(image.resize(thumb, Image.LANCZOS)))
                   for i, image in enumerate(screen_previews))
    PACKAGE.write_bytes(zip_bytes(entries))
    items = sum(len(s["Items"]) for s in dash["Screens"])
    print("Wrote %s (%d images, %d screens, %d items, %.1f MB)" % (
        PACKAGE.name, len(images), len(dash["Screens"]), items, PACKAGE.stat().st_size / 1e6))


if __name__ == "__main__":
    main()
