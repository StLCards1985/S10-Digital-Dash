param(
    [string]$SimHubPath = 'C:\Program Files (x86)\SimHub',
    [string]$OutputPath,
    [string]$ConnectorPath = (Join-Path $PSScriptRoot '..\local\DaZD.UDPConnector.dll')
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$previousDirectory = [Environment]::CurrentDirectory
Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
public sealed class S10TestAssemblyResolver : IDisposable {
    private readonly string directory;
    private readonly HashSet<string> resolving = new HashSet<string>();
    public S10TestAssemblyResolver(string directory) {
        this.directory = directory;
        AppDomain.CurrentDomain.AssemblyResolve += Resolve;
    }
    private Assembly Resolve(object sender, ResolveEventArgs args) {
        string name = new AssemblyName(args.Name).Name;
        foreach (Assembly loaded in AppDomain.CurrentDomain.GetAssemblies())
            if (loaded.GetName().Name == name) return loaded;
        lock (resolving) {
            if (!resolving.Add(name)) return null;
            try {
                string path = Path.Combine(directory, name + ".dll");
                return File.Exists(path) ? Assembly.LoadFrom(path) : null;
            }
            finally { resolving.Remove(name); }
        }
    }
    public void Dispose() { AppDomain.CurrentDomain.AssemblyResolve -= Resolve; }
}
'@
$resolver = New-Object S10TestAssemblyResolver($SimHubPath)
try {
    [Environment]::CurrentDirectory = $SimHubPath
    [void][Reflection.Assembly]::LoadFrom((Join-Path $SimHubPath 'SimHub.Plugins.dll'))
    [void][Reflection.Assembly]::LoadFrom((Resolve-Path -LiteralPath $ConnectorPath).Path)
    [void][Reflection.Assembly]::LoadFrom((Join-Path $SimHubPath 'Jint.dll'))
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $package = [IO.Compression.ZipFile]::OpenRead((Join-Path $projectRoot 'dashboard\S10 Digital Dash.simhubdash'))
    try {
        $entry = @($package.Entries | Where-Object { $_.FullName.EndsWith('.djson') })
        if ($entry.Count -ne 1) { throw 'Expected one dashboard definition.' }
        $reader = New-Object IO.StreamReader($entry[0].Open())
        try { $dashboard = $reader.ReadToEnd() | ConvertFrom-Json }
        finally { $reader.Dispose() }
    }
    finally { $package.Dispose() }
    $binding = ($dashboard.Screens[0].Items | Where-Object { $_.Name -eq 'turn_arrows' }).Bindings.Image.Formula.Expression
    if (-not $binding) { throw 'The packaged sequential-indicator binding is missing.' }
    $engine = New-Object Jint.Engine
    $setup = @'
var props = {}, root = {}, now = 0;
Date.now = function () { return now; };
function $prop(name) { return Object.prototype.hasOwnProperty.call(props, name) ? props[name] : null; }
function dashactioncount() { return 0; }
'@
    [void]$engine.Execute($setup + "`nfunction indicator() {`n" + $binding + "`n}", [string]$null)
    $manager = New-Object SimHub.Plugins.PluginManager
    $plugin = New-Object DaZD.UDPConnector.UDPConnectorDataPlugin
    $plugin.Settings = New-Object DaZD.UDPConnector.UDPConnectorDataPluginSettings
    $plugin.Settings.Mode = [DaZD.UDPConnector.ListenMode]::GAME_STARTED
    $plugin.Settings.ResetValues = $false
    $flags = [Reflection.BindingFlags]'Public,NonPublic,Instance'
    $type = $plugin.GetType()
    # Populate the receiver's queue directly: no socket, app startup or settings writes.
    $type.GetField('udpListening', $flags).SetValue($plugin, $true)
    foreach ($name in 'propertyList', 'udpDatas', 'udpDatasUpdates', 'lastUdpDataUpdated') {
        $field = $type.GetField($name, $flags)
        $field.SetValue($plugin, [Activator]::CreateInstance($field.FieldType))
    }
    $queue = $type.GetField('udpDatas', $flags).GetValue($plugin)
    $updates = $type.GetField('udpDatasUpdates', $flags).GetValue($plugin)
    $frame = New-Object GameReaderCommon.GameData
    $states = @(
        @($false, $false, 0, 0, $false, $false, 0, $false),
        @($true,  $false, 3, 5, $true,  $false, 2, $false),
        @($false, $false, 3, 5, $false, $true,  2, $false),
        @($false, $true,  7, 2, $false, $false, 4, $false),
        @($true,  $true,  7, 2, $true,  $false, 4, $false),
        @($false, $false, 7, 2, $true,  $false, 4, $true),
        @($false, $false, 0, 0, $false, $false, 0, $false)
    )
    $fields = @('TurningLeftLights', 'TurningRightLights', 'ABSMode', 'TCMode',
        'HeadlightsActive', 'FlashingLights', 'WiperMode', 'HazardLights')
    $scenarios = @()
    foreach ($state in $states) {
        $payload = [ordered]@{}
        for ($i = 0; $i -lt $fields.Count; $i++) { $payload[$fields[$i]] = $state[$i] }
        $queue[1] = ConvertTo-Json -InputObject $payload -Compress
        $updates[1] = [DateTime]::Now.AddSeconds(1)
        $plugin.DataUpdate($manager, [ref]$frame)
        $scenario = [ordered]@{
            'DataCorePlugin.CurrentGame' = 'AssettoCorsa'
            'DataCorePlugin.GameData.TurnIndicatorLeft' = 0
            'DataCorePlugin.GameData.TurnIndicatorRight' = 0
        }
        for ($i = 0; $i -lt $fields.Count; $i++) {
            $property = 'UDPConnectorDataPlugin.' + $fields[$i]
            $actual = $manager.GetPropertyValue($property)
            if ($null -eq $actual -or $actual -ne $state[$i] -or $actual.GetType() -ne $state[$i].GetType()) {
                throw "Connector property mismatch: $property returned $actual"
            }
            $scenario[$property] = $actual
        }
        $scenarios += $scenario
        $side = if ($state[7] -or ($state[0] -and $state[1])) { 'both' } elseif ($state[0]) { 'l' } elseif ($state[1]) { 'r' } else { $null }
        foreach ($night in $false, $true) {
            [void]$engine.Execute('root = {};', [string]$null)
            $scenario['DataCorePlugin.DayNightMode'] = if ($night) { 'Night' } else { 'Day' }
            $json = ConvertTo-Json -InputObject $scenario -Compress
            foreach ($elapsed in 0, 139, 140, 279, 280, 419, 420, 699, 700, 840, 980, 1120) {
                $phase = $elapsed % 700
                $expected = 'blank'
                if ($side -and $phase -lt 420) {
                    $stage = @('small', 'medium', 'large')[[int][Math]::Floor($phase / 140)]
                    $expected = "arrows_${side}_${stage}"
                    if ($night) { $expected += '_night' }
                }
                $actual = $engine.Evaluate("props = $json; now = $elapsed; indicator();", [string]$null).ToString()
                if ($actual -ne $expected) { throw "Jint sequence mismatch at ${elapsed}ms: expected $expected, got $actual" }
            }
        }
        Write-Output ('PASS: left={0} right={1} ABS={2} TC={3} lights={4} flash={5} wiper={6} hazards={7}; Jint day/night sequence verified' -f $state)
    }
    if ($OutputPath) {
        [IO.File]::WriteAllText($OutputPath, (ConvertTo-Json -InputObject $scenarios -Depth 5))
    }
    Write-Output 'PASS: supplied DLL decoded seven successive frames; packaged animation passed 168 native Jint evaluations; no UDP listener started.'
    for ($cell = 0; $cell -lt 8; $cell++) {
        $formula = ($dashboard.Screens[0].Items | Where-Object { $_.Name -eq "odo$cell" }).Bindings.Image.Formula.Expression
        if (-not $formula) { throw "The packaged odometer digit $cell is missing." }
        [void]$engine.Execute("function odometer$cell() {`n$formula`n}", [string]$null)
    }
    $mileages = @(
        @('mod_a', 390.1053696, $false, '0000242.4'),
        @('mod_a', 390.1053696, $true,  '0000242.4'),
        @('mod_a', 390.266304,  $false, '0000242.5'),
        @('mod_b', 0.0,        $false, '0000000.0'),
        @('mod_a', 390.266304,  $false, '0000242.5'),
        @('mod_c', (133611.4 * 1.609344), $false, '0133611.4'),
        @('mod_a', -1.0,       $false, '-------.-')
    )
    foreach ($case in $mileages) {
        $payload = @{ DistanceDrivenTotalKm = $case[1]; DistanceDrivenSessionKm = 0 }
        $queue[1] = ConvertTo-Json -InputObject $payload -Compress
        $updates[1] = [DateTime]::Now.AddSeconds(1)
        $plugin.DataUpdate($manager, [ref]$frame)
        $km = $manager.GetPropertyValue('UDPConnectorDataPlugin.DistanceDrivenTotalKm')
        if ($null -eq $km -or ($km -isnot [single] -and $km -isnot [int]) -or [double]$km -ne [double][single]$case[1]) {
            $detail = if ($null -eq $km) { 'null' } else { ([double]$km).ToString('R') + ' (' + $km.GetType().Name + ')' }
            throw "Connector total-distance property mismatch: expected $($case[1]), received $detail"
        }
        foreach ($night in $false, $true) {
            $props = @{
                'DataCorePlugin.CurrentGame' = 'AssettoCorsa'
                'DataCorePlugin.GameRunning' = $true
                'DataCorePlugin.GamePaused' = $case[2]
                'DataCorePlugin.GameData.CarId' = $case[0]
                'DataCorePlugin.GameData.SpeedLocalUnit' = 'KMH'
                'UDPConnectorDataPlugin.DistanceDrivenTotalKm' = $km
                'UDPConnectorDataPlugin.DistanceDrivenSessionKm' = 0
                'DataCorePlugin.DayNightMode' = $(if ($night) { 'Night' } else { 'Day' })
            }
            $json = ConvertTo-Json -InputObject $props -Compress
            $digits = ''
            for ($cell = 0; $cell -lt 8; $cell++) {
                $sprite = $engine.Evaluate("props = $json; odometer$cell();", [string]$null).ToString()
                $suffix = if ($night) { '_night' } else { '' }
                if ($sprite -notmatch ('^od_([0-9]|dash)' + $suffix + '$')) { throw "Invalid odometer sprite: $sprite" }
                $digits += if ($Matches[1] -eq 'dash') { '-' } else { $Matches[1] }
            }
            $display = $digits.Insert(7, '.')
            if ($display -ne $case[3]) { throw "Odometer mismatch: expected $($case[3]), got $display" }
        }
        Write-Output ("PASS: connector total={0} km car={1} paused={2} -> {3} miles in both palettes, without S10Odometer.dll" -f $case[1], $case[0], $case[2], $case[3])
    }
}
finally {
    $resolver.Dispose()
    [Environment]::CurrentDirectory = $previousDirectory
}
