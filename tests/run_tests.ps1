# Run the Home Planner tests headless. Usage:  .\tests\run_tests.ps1 [-k pattern] [-v]
# Uses $env:BLENDER_PATH, else 'blender' on PATH, else the Steam install.
param([string]$k = "", [switch]$v)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$blender = $env:BLENDER_PATH
if (-not $blender) {
    $cmd = Get-Command blender -ErrorAction SilentlyContinue
    if ($cmd) { $blender = $cmd.Source }
}
if (-not $blender) {
    foreach ($p in @("C:\Program Files\Blender Foundation\Blender 5.3\blender.exe",
                     "D:\SteamLibrary\steamapps\common\Blender\blender.exe",
                     "C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe")) {
        if (Test-Path $p) { $blender = $p; break }
    }
}
if (-not $blender) { throw "Blender not found. Set `$env:BLENDER_PATH." }
$extra = @()
if ($k) { $extra += @("-k", $k) }
if ($v) { $extra += "-v" }
& $blender -b --factory-startup --python-exit-code 1 --python "$root\tests\run.py" -- @extra
exit $LASTEXITCODE
