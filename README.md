<p align="center">
  <img src="assets/flaming_gsr_transparent.png" alt="Gibson Sim Racing" width="540">
</p>
<p align="center">
  <a href="https://www.simhubdash.com/">Compatible with SimHub</a>
</p>

<h1 align="center">1989 Chevrolet S10 Digital Dash</h1>

**Version 1.0** · A photo-calibrated SimHub dashboard for Assetto Corsa, featuring
the 1989 S10's VFD-style instruments, live telemetry, sequential indicators and
a low-glare night mode. Designed for a 1280×720 area on the GRID Porsche display.

![S10 dashboard sample, with speedometer, gauges and race data](preview/S10%20Digital%20Dash%20preview%20-%20cruise%2055%20mph.png)

This is an independent dashboard for SimHub and is not endorsed by SimHub.
See [features](./docs/FEATURES.TXT) and [changelog](./docs/CHANGELOG.TXT).

A SimHub dashboard for Assetto Corsa that recreates the vacuum-fluorescent (VFD) digital cluster of the 1989 Chevrolet S10. All display backgrounds are pure black: there is no tinted glass, colored panel border or plastic trim. Unlit segments are faint neutral grey, with glow confined to the illuminated elements.

The instrument geometry and daylight colors were calibrated against reference photos. That includes the curved 24-bar tachometer, the fuel/battery and coolant/oil "horn" gauges, the green speedometer and odometer, and the gear lens with its red pointer. The groups are fitted proportionally to the full 1280x720 canvas, with the odometer below the speedometer and the gear indicator restored to the bottom center beside the tachometer.

The revised turn arrows use a reference photograph for the shorter, taller outline
and the [supplied video](https://www.youtube.com/watch?v=4qigntyJW_Y) for the outward sequence.

## Install

1. Double-click [S10 Digital Dash.simhubdash](<./dashboard/S10 Digital Dash.simhubdash>), or in SimHub open **Dash Studio** and use **Import dashboard**.
2. Choose **1989 Chevrolet S10** for your GRID display, or any other screen, the same way as your other dashes.
3. When updating a pre-1.0 version, replace the existing dashboard and reload it. The title and
   internal import-folder name are now **1989 Chevrolet S10**; the dashboard ID is unchanged.
   The download filename remains `S10 Digital Dash.simhubdash` for compatibility.
4. Map a night-mode button using either option below.
5. Use the UDP connector setup below for mileage, AC Extended Controls signals and
   vehicle status. Keep **LegacyDataExtension** enabled.
6. **S10Odometer.dll is no longer required.** You can disable **S10 - Per-car odometer**
   in SimHub if installed. Its old project files have been removed; existing installed
   plugin files and saved mileage have not been deleted.

**No fonts need to be installed.** All digits, legends and icons are pre-rendered images inside the `.simhubdash` package. The dash looks identical on every device without adding anything to SimHub or Windows.

## Folder layout

- [preview/](./preview/): ten dashboard PNGs and two animated indicator GIFs, including day/night palettes.
- [fonts/](./fonts/): font information in [README.TXT](./fonts/README.TXT).
  Unlike the Z06 dashboard, this dash needs no standalone font files.
- [dashboard/](./dashboard/): importable version 1.0 package.
- [assets/](./assets/): Gibson Sim Racing logo used in this README.
- [src/](./src/): artwork renderer, package builder and preview generator.
- [tests/](./tests/): dashboard regression and optional native connector checks.
- [docs/](./docs/): version 1.0 features and reconstructed revision history.
- `artwork/`: generated sprites, ignored by Git and regenerated when rebuilding.
- `local/`: ignored local-only reference photos, original prompt and separately
  obtained third-party connector files. They are not included in the repository.

## Screens

| Screen | Contents |
| --- | --- |
| 1 - S10 Cluster + Race Data | The full cluster, plus a flag telltale, LAP / LAST / BEST times, and tire and brake temperatures |
| 2 - S10 Instrument Cluster | The cluster without the lap/time/temperature panel; flags remain available |
| 3 - S10 Cluster + Vehicle Status | Same cluster and tire/brake panel as screen 1; ABS, TC, headlights and wiper state/speed replace only the lap-timer column |

Use your existing SimHub next/previous-screen controls to reach the third page.
The corrected turn arrows and expanded odometer retain the existing VFD style.
Other gauges, gear layout, display resolution and colors are unchanged.

## GRID Porsche display layout

The target hardware is the **GRID Porsche 911 GT3 Cup Dashboard Display Unit (1920x720)**.
The dashboard itself is **1280x720**, using the full canvas with small outer margins.
The displays are reduced only enough to restore the original center stack: speedometer at the top,
odometer beneath it, and gear indicator at the bottom. The race-data panel stays at lower left and
the tachometer at lower right, leaving a clear center column. Each group is scaled uniformly;
the instruments are not stretched and the whole dash is not shrunk into a smaller output rectangle.

Use a centered 1280x720 output region, or fit the dash with its aspect ratio preserved.
At the panel's native 1920x720 resolution this leaves **320 black pixels on each side**, with no
vertical padding. Do not stretch the 1280-pixel layout to 1920 pixels or the gauges will look too wide.
The GRID previews below show this exact placement.

## Night mode (mapped button)

All three screens have day and low-glare night palettes. Every image switches, including gauge fills,
speed, gear, total mileage, flags, lap times, tire/brake temperatures, icons and static legends.
Backgrounds stay pure black. Night colors keep their meaning but are dimmer and less saturated.

- The night artwork uses 58% brightness and 80% saturation; RGB channels are capped at 148/255.
- In the supplied race preview, peak RGB falls from 255 to 145 and mean rendered luminance falls
  by about 43%. This changes the artwork, not the display's physical backlight setting.
- Telemetry continues updating normally in either palette. All items check the palette at intervals
  of 100 ms or less.

Map a button using either of the same options supported by the Z06 dashboard:

1. **Global toggle (recommended):** in **SimHub > Controls and events > New mapping**, press your
   wheel button and select **Toggle day/night brightness mode**
   (`DataCorePlugin.ToggleDayNightMode`). The dash follows `DataCorePlugin.DayNightMode`;
   reloading the dash preserves the current global mode. This action also affects any device
   day/night brightness settings you have configured in SimHub.
2. **This dash only:** in **Dash Studio**, open this dashboard's or its display device's control
   mappings and assign **Dash action A / Trigger dash action A**. Each press flips the palette.
   Holding the button does not repeatedly flip it. Reloading the dash clears this local override,
   returning to the current global mode.

The global mode and the odd/even Action A press count are combined with XOR, so either control
can flip the current palette. **Assign only one of these actions to the same physical button**;
assigning both would toggle twice and cancel the change. No button is preassigned.

## Live data

Core properties are SimHub `DataCorePlugin.GameData.*` values; the odometer uses
`UDPConnectorDataPlugin.DistanceDrivenTotalKm`. A metric speed unit switches the speedometer to km/h
and oil pressure to kPa, but **the odometer always remains in miles**. The temperature
unit setting switches coolant, tire and brake temperatures between °F and °C.

| Display | Property | Behaviour |
| --- | --- | --- |
| Speedometer | `SpeedLocal`, `SpeedLocalUnit` | Up to 3 digits with leading zeros blanked; MPH or km/h legend |
| Tachometer | `Rpms`, `MaxRpm` | 24 bars. The scale is the smallest of 6000/7200/8400/9000/9600/12000/18000/24000 RPM that covers the car's max RPM, and the RPM x100 legend is relabelled to match (0-60 like the truck for 6000) |
| Gear lens | `Gear`, `CarSettings_MaxGears` | R N 1..n, with n = 4-8 from the car; the red pointer sits just left of the selected gear like the truck's PRNDL pointer |
| Fuel | `FuelPercent` | 12 bars; the full / half / empty marks are 100 / 50 / 0 % |
| Battery voltmeter | simulated | 12.4 V with the engine off, about 13.6-14.4 V running (see below) |
| Coolant temperature | `WaterTemperature`, `TemperatureUnit` | Scale 100/200/260 °F or 40/95/125 °C |
| Oil pressure | `OilPressure`, `OilPressureUnit` | Scale 0/40/80 PSI or 0/275/550 kPa |
| Odometer | `UDPConnectorDataPlugin.DistanceDrivenTotalKm` | CSP's per-car total converted to miles; seven digits, decimal point and tenths, e.g. `0000242.4`; no TRIP or km legend |
| Turn arrows | AC: `UDPConnectorDataPlugin.TurningLeftLights/TurningRightLights/HazardLights`, then raw CSP; normalized `TurnIndicatorLeft/Right` fallback | Small -> medium -> large -> off while activated; hazards animate both sides together |
| Flag telltale | `Flag_*` | Priority: checkered, red, black, orange, yellow, blue, white, green |
| LAP / LAST / BEST | `CurrentLapTime`, `LastLapTime`, `BestLapTime` | m:ss.sss; dashes when there is no time |
| TIRE / BRAKE | `TyreTemperature*`, `BrakeTemperature*` | Top row front left / front right, bottom row rear left / rear right |
| ABS / TC (screen 3) | AC: `UDPConnectorDataPlugin.ABSMode/TCMode`, then raw CSP `AbsMode/TractionControlMode`, then `GameData.ABSLevel/TCLevel` | Reported mode/level, 00-99, with no artificial offset; not an ABS/TC intervention lamp |
| LIGHTS (screen 3) | AC: `UDPConnectorDataPlugin.HeadlightsActive/FlashingLights`, then raw CSP `HeadlightsActive/FlashingLightsActive` | ON when headlights or flash are active; OFF with grey lamp icon otherwise |
| WIPER (screen 3) | AC: `UDPConnectorDataPlugin.WiperMode`, then raw CSP `WiperMode` | OFF 00 or ON plus reported speed level; level, not physical wipe RPM |

Raw CSP fields above have the prefix `DataCorePlugin.GameRawData.CSP.Car.`.
UDP and CSP sources are used only when `DataCorePlugin.CurrentGame` is `AssettoCorsa`.
An explicit false/zero is authoritative: it does not fall through to another source.
Missing/invalid vehicle-status values display `--`, not a fabricated OFF or level.
Outside AC, ABS/TC use normalized levels; LIGHTS/WIPER show unavailable.

## Persistent mileage

The odometer now reads **CSP's total distance for the current car**, sent by the
existing connector. `LegacyDataExtension` exports `ac.getCar(0).distanceDrivenTotalKm`
as `UDPConnectorDataPlugin.DistanceDrivenTotalKm`. The dashboard displays that
reported total; neither it nor the receiver maintains its own mileage record.
There is no second speed integrator and no separate odometer plugin dependency.

[CSP's odometer documentation](https://github.com/ac-custom-shaders-patch/acc-extension-config/wiki/Cars-%E2%80%93-Analog-odometers)
describes saved per-car analog odometer distance between sessions, the relative
state path `extension/state/odometers.ini`, and recognition of Content Manager /
Sidekick mileage. That documentation does not establish that the exported Lua
field uses exactly the same storage or merging rules. The connector fixtures
do not test persistence in a live game: verify it on your installation and back
up existing CSP state before moving or editing it.

- Format: **seven integer digits, decimal point, one fractional digit**. `0000242.4`
  is only a formatting example, never a fixed or seeded value.
- Conversion: `miles = totalKilometres / 1.609344`, rounded to the nearest tenth.
  Leading zeros remain; maximum is **9999999.9**, held rather than rolled over.
  Fractional precision is limited by the connector's Single-precision numeric data:
  at high totals, tenths can skip or be inaccurate even though they are displayed.
- All three screens and both palettes use the same source. Changing MPH/KMH does
  not change the odometer's miles. Pausing does not blank a valid total.
- Only **total** distance is used, never `DistanceDrivenSessionKm`, `SessionOdo`,
  elapsed time or the old companion's total. Switching cars displays the new
  total delivered by CSP rather than accumulating one shared dashboard counter.
- `-------.-` means the total is missing/invalid, AC is stopped, or another game
  is selected. A genuine zero displays `0000000.0`. No last-value or zero fallback
  is fabricated. Check the exact UDP property in SimHub's Available properties.
- Keep **LegacyDataExtension enabled** and **reset/clear values on game stop**
  enabled in the receiver. A stopped sender can leave stale values, including
  an old car's total, until reset; the unmodified receiver exposes no packet-age
  or matching internal-car-ID field to validate that data independently.
- The v0.4 companion's `SimHub\PluginsData\S10Odometer\mileage.json` is not read, modified
  or automatically merged into CSP. Keep it as a backup if you used the old plugin.
  The totals can differ because the two trackers cover different driving history;
  adding them together would risk double-counting.

**Live check:** With the connector running, inspect
`UDPConnectorDataPlugin.DistanceDrivenTotalKm` in SimHub and confirm the displayed
miles agree after conversion. Drive far enough for the rounded tenth to change,
then end and restart a session with the same car and check the reported total.
Repeat with another mod and return to the first car. If values do not update or
follow the car, check the Lua app, extension, receiver settings and property first;
do not assume a retained value is current.

## Assetto Corsa Extended Controls / UDP connector

The connector is used by the odometer, both arrows and the vehicle-status page.
Neither `SimHubUDPConnector.lua` nor `DaZD.UDPConnector.dll` needs modification.
The main Lua script loads **LegacyDataExtension**, which exports the required CSP
car fields. The DLL publishes them as `UDPConnectorDataPlugin.<field>`.

On the racing PC (reuse your existing working installation if already configured):

1. Obtain the UDP Connector plugin from its [official distribution](https://www.overtake.gg/downloads/simhub-udpconnector-assetto-app-example-with-additional-datas.74471/).
   With SimHub closed, copy `DaZD.UDPConnector.dll` into the SimHub installation
   folder, normally `C:\Program Files (x86)\SimHub`. Restart and enable **UDP Connector**.
2. Install/enable the **complete** [SimHubUDPConnector Lua app](https://github.com/Dasde/SimHubUDPConnector/releases)
   through Content Manager and open its window in AC. A standalone `.lua` file
   is not a complete app: its manifest, extensions and support files are also required.
3. Enable **LegacyDataExtension** in the Lua app. Use matching host/port settings,
   normally `127.0.0.1:20777` on the same PC. Keep reset/clear-values-on-game-stop
   enabled in the SimHub plugin to avoid retaining the previous session's values.
4. Use Extended Controls to operate the car's indicators, lights, wipers, ABS and TC.
   Check SimHub's Available properties for the exact UDP names in the table above.
5. Re-import this dashboard and select **1989 Chevrolet S10**.

The arrows now prioritize the connector's lamp state rather than AC's normalized
indicator fields (which return zero). Native CSP lamp fields provide a fallback.
The pre-v0.7 binding displayed a fixed sprite for a held-on signal. Version 1.0
now animates three separate nested outlines, one at a time:

**Small (140 ms) -> medium (140 ms) -> large (140 ms) -> all off (280 ms) -> repeat.**

This approximately 700 ms cycle follows the supplied video. A single combined
image binding gives both hazard arrows the same clock and stage, including when
only `HazardLights` is true and the side flags are false. The binding refreshes
every 33 ms; it does not rely on the game or connector to generate blinking.
The other gauges do not dim as they do in the reference video's faulty cluster.

Deactivation clears the arrows immediately. Reactivation, direction changes,
car/game changes and clock rollback restart at the small outline; game stop
also clears them. If a source already pulses its activation flag, each on-pulse
starts the sequence and each off-pulse clears it. No extra dashboard-button
mapping or Lua/DLL modification is required. A compatible car/CSP version must
actually expose the requested functions.

The DLL does not publish a packet-age property. If the Lua sender stops while the
game is still running, its last values can remain until the connector resets;
verify the properties are changing when troubleshooting. No heartbeat is invented.
All unrelated working telemetry is unchanged. Mileage no longer uses the old companion.

## Differences from the real truck

- **Battery** voltage is not provided by Assetto Corsa, so it is simulated from engine RPM.
- **Coolant temperature and oil pressure** use the car's data when the sim reports it. Otherwise they are simulated from RPM, warming to 195-215 °F and rising with load, so the gauges behave like the truck's.
- **The odometer shows CSP's per-car mileage through the connector**, with seven integer digits and tenths rather than the truck's original counter format.
- **The gear lens reads R N 1..n** instead of P R N D D 2 1, because sim cars use numbered gears. The lettering and pointer match the truck's lens.
- **The tach scale adapts** to the car's redline instead of fixing 0-6000 RPM.
- **The flag telltale and race-data panel** are additions in the same VFD style; the truck had no equivalents.
- **Black backgrounds, the repacked 1280x720 layout and the optional night palette** are intentional changes for this display.

## Previews

All preview images are in [preview/](./preview/), produced by running the dashboard's own bindings with sample telemetry:

- `S10 Digital Dash preview - race, yellow flag.png`: screen 1 at 112 MPH under a yellow flag
- `S10 Digital Dash preview - cruise 55 mph.png`: screen 1 cruising with the left arrow lit
- `S10 Digital Dash preview - metric 231 kmh.png`: metric units, a 9000 RPM tach scale and a blue flag
- `S10 Digital Dash preview - cluster only screen.png`: screen 2
- `S10 Digital Dash preview - night racing.png`: screen 1 with the low-glare palette
- `S10 Digital Dash preview - cluster only night.png`: screen 2 with the low-glare palette
- `S10 Digital Dash preview - GRID Porsche 1920x720.png`: the 1280x720 day layout centered on the physical panel
- `S10 Digital Dash preview - GRID Porsche 1920x720 night.png`: the same placement in night mode
- `S10 Digital Dash preview - vehicle status.png`: screen 3 with connector telemetry and the right arrow lit
- `S10 Digital Dash preview - vehicle status night.png`: screen 3 in the existing night palette
- [Sequential indicators](<./preview/S10 Digital Dash preview - sequential indicators.gif>): animated left, right, then hazards
- [Sequential indicators, night](<./preview/S10 Digital Dash preview - sequential indicators night.gif>): the same sequence in the night palette

All previews except the two GRID previews are native 1280x720. GRID previews are 1920x720 with black side margins.
The PNGs show the large-arrow stage; use the GIFs to see the actual sequence.

## Rebuilding

You only need this to change the artwork or bindings. It requires Windows, Python 3,
Node.js and the installed fonts described in [fonts/README.TXT](./fonts/README.TXT).
From the repository root, install the Python dependencies with `python -m pip install -r requirements.txt`.
The generated `artwork/` folder is not tracked, so render it before building.

```powershell
python -m src.render_artwork    # renders day/night artwork\ and manifest.json
python -m src.build_dashboard   # writes dashboard\S10 Digital Dash.simhubdash
python -m src.create_previews   # writes PNGs and animated indicator GIFs into preview\
python -m unittest discover -s tests -v
.\tests\test_udp_connector.ps1  # optional native DLL/Jint checks; see below
```

For the optional native connector test, place your independently obtained
`DaZD.UDPConnector.dll` in `local/`, or pass `-ConnectorPath` with its path.
It also requires an installed SimHub; it does not open a socket or write settings.
The standard Python regression tests do not require the connector DLL.

The obsolete v0.4 companion's project DLL, source and dedicated build/test scripts
have been removed. The current connector and its tests remain in use.

`build_dashboard.py` runs all 83 unique JavaScript bindings against 6,008 day/night telemetry scenarios.
It fails if any binding errors or returns an image that is not in the package. The focused tests
check both toggle controls and return-to-day behavior, live telemetry while night mode is active,
black panel backgrounds, dimmed counterparts for every asset, 1280x720 layout coverage, the
original center-stack placement with clearance between the lower panels, and unstretched
centering on the 1920x720 panel. They also check kilometre-to-mile conversion,
seven digits plus tenths, rounding/capping, zero/invalid values, retained paused
readings and car-total changes without any companion properties.
Connector checks cover actual Boolean/integer/Single values from the supplied DLL,
168 timed indicator evaluations, and mileage decoding/display in the installed
SimHub Jint engine without loading S10Odometer.dll.
Dashboard tests cover source priority, off/unknown values, steady-signal animation,
exact stage boundaries/repeats, cancellation/restarts, hazard-only activation,
three separate nested outlines, vehicle-status layering, unchanged shared areas
and all three thumbnails.
These are fixture-based tests, not a live-car or physical GRID test. CSP's
analog-odometer persistence is documented upstream; persistence of the exported
Lua field has not been exercised by these fixtures.

`LAYOUT`, `NIGHT_BRIGHTNESS` and `NIGHT_SATURATION` in `render_artwork.py` control placement and
the night palette. Rebuild and re-import after changing them.

For rendering, `render_artwork.py` reads Arial from `C:\Windows\Fonts` and EurasiaEx from SimHub's `DashFonts` folder. These are needed only for rebuilding, not for using the dash. See [fonts/README.TXT](./fonts/README.TXT) for the filenames; installed font files have not been copied or moved.

## Licensing and attribution

This project's original files are provided under the [MIT License](./LICENSE).
SimHub, Assetto Corsa, Chevrolet and their respective marks belong to their owners.
The Gibson Sim Racing logo is used with permission and is not covered by the
project's MIT license. The separately obtained UDP connector and fonts are
subject to their own terms; they are not included as standalone files.
Reference photos and the original prompt stay local and are excluded by `.gitignore`.
