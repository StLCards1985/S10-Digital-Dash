1989 CHEVROLET S10 FOR SIMHUB
============================

Dashboard version: 1.0
The project's original files are available under the MIT License; see LICENSE.
See docs\FEATURES.TXT for the feature overview and docs\CHANGELOG.TXT for the
reconstructed pre-1.0 revision history.

A SimHub dashboard for Assetto Corsa that recreates the vacuum-fluorescent
(VFD) digital cluster of the 1989 Chevrolet S10. All display backgrounds are
pure black, without tinted glass, colored panel borders or plastic trim.
Unlit segments are faint neutral grey; glow stays around lit elements.

Every segment, bar, legend and icon was rendered from the reference photos
(Digital Dash 01.jpeg and Digital Dash 02.jpeg) and checked for shape and
daylight colour. The artwork includes the curved 24-bar tachometer, fuel,
battery, coolant and oil gauges, green speedometer and odometer, and the gear
lens with its red pointer. The groups are fitted proportionally to the full
1280x720 canvas. The odometer sits below the speedometer and the gear
indicator is restored to the bottom center beside the tachometer.

The corrected turn arrows use Digital Dash 03.jpg for the shorter, taller
outline and this video for the outward sequence:
https://www.youtube.com/watch?v=4qigntyJW_Y

INSTALL
-------

1. Double-click "dashboard\S10 Digital Dash.simhubdash", or open Dash Studio in SimHub
   and choose "Import dashboard".
2. Choose "1989 Chevrolet S10" for your GRID display, or another
   screen, as you would with any other dash.
3. When updating a pre-1.0 version, replace the existing dash and reload it.
   Its title and internal import-folder name are now "1989 Chevrolet S10";
   the dashboard ID is unchanged. The download filename remains
   "S10 Digital Dash.simhubdash" for compatibility.
4. Map a night-mode button using either option below.
5. Use the UDP setup below for mileage, Extended Controls signals and
   vehicle status. Keep LegacyDataExtension enabled.
6. S10Odometer.dll is NO LONGER REQUIRED. You can disable "S10 - Per-car
   odometer" in SimHub if installed. Its old project files have been removed;
   installed plugin files and saved mileage have not been deleted.

No fonts need to be installed. All digits, legends and icons are pre-rendered
images inside the .simhubdash package. The dash looks the same on every device
without adding anything to SimHub or Windows.

FOLDER LAYOUT
-------------

  preview\        Ten dashboard PNGs and two animated indicator GIFs.
  fonts\          Font information in fonts\README.TXT. Unlike the Z06
                  dashboard, this dash needs no standalone font files.
  dashboard\      Importable SimHub dashboard.
  assets\         Gibson Sim Racing logo used in README.md.
  src\            Artwork renderer, package builder and preview generator.
  tests\          Dashboard and optional native connector tests.
  docs\           Version 1.0 features and reconstructed changelog.
  artwork\        Generated sprites; ignored by Git.
  local\          Reference photos, original prompt and separately obtained
                  connector files; local-only and ignored by Git.

SCREENS
-------

Screen 1 - S10 Cluster + Race Data:
  The full cluster, plus a flag telltale, LAP / LAST / BEST times, and tire
  and brake temperatures.

Screen 2 - S10 Instrument Cluster:
  The cluster without the lap/time/temperature panel; flags remain available.

Screen 3 - S10 Cluster + Vehicle Status:
  Same cluster and tire/brake panel as screen 1. ABS, TC, headlights and
  wiper state/speed replace only the lap-timer column.

Use your existing next/previous-screen controls to reach the third page.
The corrected arrows and expanded odometer keep the existing VFD style.
Other gauges, gear layout, resolution and colors are unchanged.

GRID PORSCHE DISPLAY LAYOUT
--------------------------

Hardware: GRID Porsche 911 GT3 Cup Dashboard Display Unit, 1920x720 pixels.
Dashboard layout: 1280x720 pixels, using the full canvas with small outer
margins. The displays are reduced only enough to restore the original center
stack: speedometer at the top, odometer beneath it, and gear indicator at the
bottom. Race data stays at lower left and the tachometer at lower right,
leaving a clear center column. Each group is scaled uniformly; instruments
are not stretched and the whole dash is not shrunk into a smaller rectangle.

Use a centered 1280x720 output region, or fit with the aspect ratio preserved.
At the panel's native resolution this leaves 320 black pixels on each side,
with no vertical padding. Do not stretch the 1280-pixel layout to 1920 pixels
or the gauges will look too wide. The GRID previews show this exact placement.

NIGHT MODE (MAPPED BUTTON)
-------------------------

All three screens have day and low-glare night palettes. Every image switches:
gauges, speed, gear, total mileage, flags, lap times, tire/brake temperatures,
icons and static legends. Backgrounds stay pure black. Night colors retain
their meaning but are dimmer and less saturated.

- Night artwork uses 58% brightness and 80% saturation, capped at 148/255 RGB.
- In the race preview, peak RGB drops from 255 to 145 and mean rendered
  luminance is about 43% lower. This changes the artwork, not the physical
  display's backlight setting.
- Telemetry updates normally in both palettes. All items check the palette
  at intervals of 100 ms or less.

Map a button using either of the same options as the Z06 dashboard:

1. Global toggle (recommended):
   SimHub > Controls and events > New mapping.
   Press your wheel button and select "Toggle day/night brightness mode"
   (DataCorePlugin.ToggleDayNightMode).
   The dash follows DataCorePlugin.DayNightMode. Reloading the dash preserves
   the current global mode. This action also affects any device day/night
   brightness settings configured in SimHub.

2. This dash only:
   In Dash Studio, open this dashboard's or its display device's control
   mappings and assign "Dash action A" / "Trigger dash action A".
   Each press flips the palette; holding the button does not repeatedly
   flip it. Reloading clears this local override and returns to the current
   global mode.

Global mode and the odd/even Action A press count are combined with XOR, so
either control can flip the current palette. Assign only ONE of these actions
to the same physical button; assigning both would toggle twice and cancel the
change. No button is preassigned.

LIVE DATA
---------

Core properties are SimHub DataCorePlugin.GameData values. The odometer uses
UDPConnectorDataPlugin.DistanceDrivenTotalKm. A metric unit switches the speedometer
to km/h and oil pressure to kPa. The odometer ALWAYS remains in miles.
The temperature unit setting switches coolant, tire and brake temperatures
between Fahrenheit and Celsius.

Display                 Property                         Behaviour
----------------------  ------------------------------  ----------------------
Speedometer             SpeedLocal, SpeedLocalUnit       Up to 3 digits, MPH
                                                         or km/h
Tachometer              Rpms, MaxRpm                     24 bars. Uses the
                                                         smallest scale from
                                                         6000 to 24000 RPM that
                                                         covers the car's
                                                         maximum RPM. The
                                                         RPM x100 legend
                                                         adjusts to match.
Gear lens               Gear, CarSettings_MaxGears       R N 1..n, where n is
                                                         4-8 gears. Red pointer
                                                         indicates selection.
Fuel                    FuelPercent                     12 bars; full,
                                                         half and empty marks
                                                         at 100, 50 and 0%.
Battery voltmeter       Simulated                       12.4 V with engine
                                                         off; about 13.6-14.4 V
                                                         running.
Coolant temperature     WaterTemperature,                Scale 100/200/260 F
                        TemperatureUnit                  or 40/95/125 C.
Oil pressure            OilPressure, OilPressureUnit     Scale 0/40/80 PSI or
                                                         0/275/550 kPa.
Odometer                UDPConnectorDataPlugin.         Seven digits + decimal
                        DistanceDrivenTotalKm           + tenths, in miles.
                                                         No TRIP or km label.
Turn arrows             UDP/CSP signal + hazard flags;  Small -> medium ->
                        otherwise TurnIndicator*        large -> off sequence.
Flag telltale           Flag_*                          Priority: checkered,
                                                         red, black, orange,
                                                         yellow, blue, white,
                                                         green.
LAP / LAST / BEST       CurrentLapTime, LastLapTime,     m:ss.sss; dashes
                        BestLapTime                      when there is no time.
TIRE / BRAKE            TyreTemperature*,                Top row: front left
                        BrakeTemperature*                and right. Bottom
                                                         row: rear left and
                                                         right.

VEHICLE-STATUS PAGE DATA SOURCES
-------------------------------

In Assetto Corsa, prefer these UDPConnectorDataPlugin properties:
  Left arrow:   TurningLeftLights
  Right arrow:  TurningRightLights
  Hazards:      HazardLights
  ABS:          ABSMode
  TC:           TCMode
  LIGHTS:       HeadlightsActive or FlashingLights
  WIPER:        WiperMode

Fallback prefix: DataCorePlugin.GameRawData.CSP.Car.
  Left/right:   TurningLeftLights / TurningRightLights
  Hazards:      HazardLights
  ABS / TC:     AbsMode / TractionControlMode
  LIGHTS:       HeadlightsActive / FlashingLightsActive
  WIPER:        WiperMode

ABS/TC then fall back to DataCorePlugin.GameData.ABSLevel/TCLevel.
Arrows then fall back to DataCorePlugin.GameData.TurnIndicatorLeft/Right.
UDP/CSP sources are used only when CurrentGame is AssettoCorsa.

ABS and TC show the reported mode/level, 00-99, without adding an offset;
these are not intervention lamps. LIGHTS shows ON for lights/flash, otherwise
OFF with a grey lamp icon. WIPER shows OFF 00 or ON plus its reported speed
level, not physical wipe RPM. Missing/invalid status shows --.
False/zero is authoritative and does not fall through to another source.
Outside AC, ABS/TC use normalized levels; LIGHTS/WIPER show unavailable.

PERSISTENT MILEAGE
------------------

The odometer reads CSP's total distance for the current car through the
existing UDP connector. LegacyDataExtension exports:

  ac.getCar(0).distanceDrivenTotalKm
  -> UDPConnectorDataPlugin.DistanceDrivenTotalKm

CSP supplies the total; neither the dashboard nor receiver maintains its own
mileage record. The dashboard no longer integrates speed or requires
S10Odometer.dll.

CSP's analog odometer documentation describes saved per-car distance between
sessions, relative state path extension/state/odometers.ini, and recognition
of Content Manager / Sidekick mileage. It does not establish that the
exported Lua field uses exactly the same storage or merging rules.
Connector fixtures do not test persistence in a live game. Verify it on your
installation and back up existing CSP state before moving or editing it.
Source:
https://github.com/ac-custom-shaders-patch/acc-extension-config/wiki/Cars-%E2%80%93-Analog-odometers

- Format is SEVEN integer digits, decimal point and one fractional digit.
  0000242.4 is a format example only, never a fixed or seeded value.
- Miles = total kilometres / 1.609344, rounded to the nearest tenth.
  Leading zeros remain. The display holds at 9999999.9 rather than rolling
  over. The connector uses Single-precision numeric data, so at high totals
  tenths can skip or be inaccurate even though they are displayed.
- All pages and palettes use this source. MPH/KMH settings do not change
  the odometer's miles, and pausing does not blank a valid total.
- Only total distance is used, never DistanceDrivenSessionKm, SessionOdo,
  elapsed time or the old companion's total. Changing cars displays the
  new total delivered by CSP, not one shared dashboard counter.
- -------.- means missing/invalid total, AC stopped, or another game
  selected. A genuine zero displays 0000000.0. No last-value/zero fallback
  is fabricated. Check the exact UDP property in SimHub Available properties.
- Keep LegacyDataExtension and receiver reset/clear-values-on-game-stop
  enabled. A stopped sender can leave stale data (including the previous
  car's total) until reset. The unmodified receiver has no packet-age or
  matching internal-car-ID field to independently validate that data.
- The v0.4 companion's SimHub\PluginsData\S10Odometer\mileage.json is not read,
  modified or merged into CSP. Keep it as a backup. Totals can differ
  because the trackers cover different driving history; adding the two
  together would risk double-counting.

LIVE CHECK: With the connector running, inspect
UDPConnectorDataPlugin.DistanceDrivenTotalKm in SimHub and confirm that the
displayed miles agree after conversion. Drive far enough for the rounded
tenth to change, then end and restart a session with the same car and check
the reported total. Repeat with another mod and return to the first car.
If values do not update or follow the car, check the Lua app, extension,
receiver settings and property first; do not assume a retained value is current.

ASSETTO CORSA EXTENDED CONTROLS / UDP CONNECTOR
----------------------------------------------

The odometer, both arrows and the status page use the UDP connector.
SimHubUDPConnector.lua and DaZD.UDPConnector.dll do NOT need modification.
The main Lua script loads LegacyDataExtension; that extension exports the
CSP car fields, and the DLL publishes UDPConnectorDataPlugin.<field>.

On the racing PC, reuse the existing working installation if configured:

1. Obtain the UDP Connector from its official distribution:
   https://www.overtake.gg/downloads/simhub-udpconnector-assetto-app-example-with-additional-datas.74471/
   Close SimHub, copy DaZD.UDPConnector.dll to its installation folder
   (normally C:\Program Files (x86)\SimHub), restart and enable UDP Connector.
2. Install/enable the COMPLETE Lua app via Content Manager and open its
   window in AC: https://github.com/Dasde/SimHubUDPConnector/releases
   The main .lua alone is not a full app; the manifest, extensions
   and support files are also needed.
3. Enable LegacyDataExtension. Match host/port in the Lua app and SimHub,
   normally 127.0.0.1:20777. Keep reset/clear-values-on-game-stop enabled.
4. Use Extended Controls for the car's signals, lights, wipers, ABS and TC.
   Check the exact UDP properties listed above in SimHub Available properties.
5. Re-import and select "1989 Chevrolet S10".

The arrows prefer the connector's actual lamp state over AC's normalized
indicator fields, which return zero. Native CSP lamp data is the fallback.
The pre-v0.7 binding displayed a fixed sprite while a signal stayed on.
Version 1.0 animates three separate nested outlines, one at a time:

  Small (140 ms) -> medium (140 ms) -> large (140 ms) -> off (280 ms)
  Repeat while activated.

The approximately 700 ms cycle follows the supplied video. One combined
image binding keeps both hazard arrows synchronized, even if only HazardLights
is true and the individual side flags are false. It refreshes every 33 ms
and does not rely on the game/connector to produce blinking. Other gauges
do not dim as they do in the reference video's faulty cluster.

Deactivation clears the arrows immediately. Reactivation, direction changes,
car/game changes and clock rollback restart at the small outline. Game stop
also clears them. If a source already pulses its activation flag, every
on-pulse starts the sequence and every off-pulse clears it.
No extra dashboard button mapping or Lua/DLL modification is required.
The car/CSP version must expose the requested functions.

The DLL does not expose packet age. If the Lua sender stops while the game
is running, its last values can remain until the connector resets. Verify
the properties are changing when troubleshooting.
Other working telemetry is unchanged. Mileage no longer uses the companion.

DIFFERENCES FROM THE REAL TRUCK
-------------------------------

- Assetto Corsa does not provide battery voltage, so it is simulated from
  engine RPM.
- Coolant temperature and oil pressure use the car's data when the sim
  reports it. Otherwise they are simulated from RPM; coolant warms to
  195-215 F and oil pressure rises with load.
- The odometer shows CSP's per-car miles through the connector, with seven
  integer digits and tenths instead of the original truck counter format.
- The gear lens reads R N 1..n instead of P R N D D 2 1 because sim cars use
  numbered gears. The lettering and pointer match the truck's lens.
- The tach scale adapts to the car's redline instead of being fixed at
  0-6000 RPM.
- The flag telltale and race-data panel are additions in the same VFD style;
  the truck had no equivalents.
- Black backgrounds, the repacked 1280x720 layout and the optional night
  palette are intentional changes for this display.

PREVIEWS
--------

All preview images are in the preview\ folder. They were produced by running
the dashboard's own bindings with sample telemetry:

- S10 Digital Dash preview - race, yellow flag.png: screen 1 at 112 MPH under
  a yellow flag.
- S10 Digital Dash preview - cruise 55 mph.png: screen 1 cruising with the
  left arrow lit.
- S10 Digital Dash preview - metric 231 kmh.png: metric units, a 9000 RPM tach
  scale and a blue flag.
- S10 Digital Dash preview - cluster only screen.png: screen 2.
- S10 Digital Dash preview - night racing.png: screen 1 in night mode.
- S10 Digital Dash preview - cluster only night.png: screen 2 in night mode.
- S10 Digital Dash preview - GRID Porsche 1920x720.png: the 1280x720 day
  layout centered on the physical panel.
- S10 Digital Dash preview - GRID Porsche 1920x720 night.png: the same
  placement in night mode.
- S10 Digital Dash preview - vehicle status.png: screen 3, connector
  telemetry and the right arrow lit.
- S10 Digital Dash preview - vehicle status night.png: screen 3 at night.
- S10 Digital Dash preview - sequential indicators.gif: animated left,
  right, then hazards.
- S10 Digital Dash preview - sequential indicators night.gif: the same
  sequence in the night palette.

All previews except the two GRID previews are native 1280x720. The GRID
previews are 1920x720 with black side margins.
PNGs show the large-arrow stage. Use the GIFs to see the actual sequence.

REBUILDING
----------

You only need these steps to change the artwork or bindings. Requirements:
Windows, Python 3, Node.js and the installed fonts described in
fonts\README.TXT. Run from the repository root:

  python -m pip install -r requirements.txt
    Installs Pillow and numpy.
  python -m src.render_artwork
    Renders day/night artwork, sprites and manifest.json.
  python -m src.build_dashboard
    Writes dashboard\S10 Digital Dash.simhubdash and validates the bindings.
  python -m src.create_previews
    Writes PNGs and animated indicator GIFs into preview\.
  python -m unittest discover -s tests -v
    Runs the focused dashboard regression checks.
  .\tests\test_udp_connector.ps1
    Optional DLL/Jint checks; put the separately obtained DLL in local\ or
    pass -ConnectorPath. Requires installed SimHub, no socket/settings writes.

The generated artwork\ folder is ignored by Git and must be rendered before
building. The Python regression tests do not require the connector DLL.

The obsolete v0.4 companion's project DLL, source and dedicated build/test
scripts have been removed. The current connector and its tests remain in use.

build_dashboard.py runs all 83 unique JavaScript bindings against 6,008
day/night telemetry scenarios. It fails if a binding errors or returns an
image that is not in the package.

The focused tests cover both toggle controls and return-to-day behavior,
live telemetry during night mode, black panel backgrounds, dimmed twins for
every asset, 1280x720 layout coverage, the original center-stack placement
with clearance between the lower panels, and unstretched centering on
1920x720. Mileage tests check conversion, seven digits plus tenths, rounding,
capping, zero/invalid values, retained paused readings and car-total changes
without companion properties.
Connector tests use real Boolean/integer/Single values from the supplied DLL.
The indicator binding passes 168 timed evaluations in SimHub's Jint; mileage
decoding/display is also tested without loading S10Odometer.dll.
Dashboard checks cover priority, off/unknown states, held-signal animation,
stage boundaries/repeats, cancellation/restarts, hazard-only activation,
three separate nested outlines, new-page layering, shared areas and all
three thumbnails.
These are fixture tests, not a live-game or physical GRID test. CSP's analog
odometer persistence is documented upstream; persistence of the exported Lua
field has not been exercised by these fixtures.

LAYOUT, NIGHT_BRIGHTNESS and NIGHT_SATURATION in render_artwork.py control
placement and the night palette. Rebuild and re-import after changing them.

For rendering, render_artwork.py reads Arial from C:\Windows\Fonts and
EurasiaEx from SimHub's DashFonts folder. These fonts are needed only for
rebuilding, not for using the dash. See fonts\README.TXT for the filenames.
Installed font files have not been copied or moved.
