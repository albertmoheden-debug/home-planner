# SPDX-License-Identifier: GPL-3.0-or-later
# Home Planner setup for Windows. Safe to run again: every step checks before it changes anything.
#
#   powershell -ExecutionPolicy Bypass -File tools\setup.ps1 [-Port 9877] [-Client claude-code|codex|claude-desktop|none]
#                                                           [-InstallMissing] [-ToolsDir <folder>] [-BlenderPath <exe>] [-PortableBlender]
#   powershell -ExecutionPolicy Bypass -File tools\setup.ps1 -ListBlender    # only show which Blender it would use
#   -SummaryPath <file.json> also writes the summary there ("failed" and "step" if it stops), for a background run
#
# Installs the same set as the reference setup:
#   - Blender 5.1 or newer (the first one found, -BlenderPath, or -PortableBlender: the blender.org zip, no admin rights)
#   - Blender Lab's MCP add-on: the pinned v1.0.0 zip (checksum checked), installed as if from lab.blender.org
#   - Blender preferences: Allow Online Access on (the MCP add-on needs it), MCP port, MCP starts with Blender
#   - Blender Lab's MCP server (blmcp): source archive of a pinned commit (checksum checked), in its own venv
#   - the Home Planner add-on from this repository
#   - the MCP server registered in the chat client (Claude Code automatically; others: printed)
# Respects $env:BLENDER_USER_RESOURCES (used by the tests to keep a separate Blender profile).
param(
    [int]$Port = 9877,
    [ValidateSet("claude-code", "codex", "claude-desktop", "none")][string]$Client = "claude-code",
    [switch]$InstallMissing,
    [string]$ToolsDir = (Join-Path $env:USERPROFILE "Home Planner\tools"),
    [string]$BlenderPath = $env:BLENDER_PATH,
    [switch]$ListBlender,
    [switch]$PortableBlender,
    [string]$PortableDir = (Join-Path $env:USERPROFILE "Home Planner\Blender"),
    [string]$SummaryPath
)
$PortableVersion = "5.3.0"
$PortableZip = "https://download.blender.org/release/Blender5.3/blender-$PortableVersion-windows-x64.zip"
$PortableSha = "3ac567a63d59d9934f7b9213bfb27ba05760e1fb366f8f55c381573ec3eabfa8"
$ErrorActionPreference = "Stop"
$Repo = Split-Path -Parent $PSScriptRoot
$McpCommit = "dbbf836ad4b1025f14a2b3b504c43903f39e0b04"
$McpArchive = "https://projects.blender.org/api/v1/repos/lab/blender_mcp/archive/$McpCommit.zip"
$McpArchiveSha = "fa2c63f79b84a99a82f0af184ad8f45faa82a4ad2d500fdaaa73f8d582cb8db6"
$McpZip = "https://projects.blender.org/lab/blender_mcp/releases/download/v1.0.0/mcp-1.0.0.zip"
$McpZipSha = "838c3449f01015c861290658ae67f122f0846f7882f60a5dfda0ef7e6a9b8403"
$summary = [ordered]@{}
function WriteSummary($s) {
    if ($SummaryPath) { [IO.File]::WriteAllText($SummaryPath, ($s | ConvertTo-Json), (New-Object Text.UTF8Encoding $false)) }
}
trap {
    # Running in the background: leave the reason where the AI looks for the result.
    $summary.failed = "$_"
    $summary.step = $script:CurrentStep
    WriteSummary $summary
    break
}

function Step($t) { $script:CurrentStep = $t; Write-Host ""; Write-Host "== $t" -ForegroundColor Cyan }
function Have($cmd) { return [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }
function WingetInstall($id, $what) {
    if (-not $InstallMissing) { throw "$what is missing. Install it, or run again with -InstallMissing (uses winget: $id)." }
    if (-not (Have "winget")) { throw "$what is missing and winget is not available. Install $what by hand." }
    winget install --id $id -e --accept-package-agreements --accept-source-agreements
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
}
function BlenderVersion($exe) {
    # A Blender that will not start (half-unpacked, broken install) counts as no Blender.
    try { $out = & $exe --version 2>$null | Select-Object -First 1 } catch { return $null }
    if ($out -match "Blender (\d+)\.(\d+)") { return [version]"$($Matches[1]).$($Matches[2])" }
    return $null
}
function RunBlender([string[]]$a) {
    # Blender writes warnings to stderr; judge by the exit code only.
    $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    $o = & $script:Blender @a 2>&1 | ForEach-Object { "$_" }
    $ErrorActionPreference = $old
    if ($LASTEXITCODE -ne 0) { $o | Select-Object -Last 15 | Write-Host; throw "Blender failed: $($a -join ' ')" }
    return $o
}

# 1. Blender -------------------------------------------------------------------------
Step "Blender 5.1 or newer"
$cands = @()
if ($BlenderPath) { $cands += $BlenderPath }
$c = Get-Command blender -ErrorAction SilentlyContinue
if ($c) { $cands += $c.Source }
$cands += Get-ChildItem "C:\Program Files\Blender Foundation\Blender*\blender.exe" -ErrorAction SilentlyContinue |
    Sort-Object FullName -Descending | ForEach-Object FullName
$cands += @("C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe", "D:\SteamLibrary\steamapps\common\Blender\blender.exe")
$PortableExe = Join-Path $PortableDir "blender-$PortableVersion-windows-x64\blender.exe"
if ($PortableBlender) { $cands = @($PortableExe) + $cands } else { $cands += $PortableExe }
if ($PortableBlender -and -not (Test-Path $PortableExe) -and -not $ListBlender) {
    # Blender from blender.org as a zip: no installer, no administrator rights.
    Write-Host "Downloading Blender $PortableVersion (about 425 MB) to $PortableDir"
    New-Item -ItemType Directory -Force $PortableDir | Out-Null
    $bzip = Join-Path $PortableDir "blender-$PortableVersion-windows-x64.zip"
    $ProgressPreference = "SilentlyContinue"
    if (-not (Test-Path $bzip)) { Invoke-WebRequest $PortableZip -OutFile $bzip -UseBasicParsing }
    if ((Get-FileHash $bzip -Algorithm SHA256).Hash.ToLower() -ne $PortableSha) {
        Remove-Item -LiteralPath $bzip; throw "The Blender zip has the wrong checksum"
    }
    if (Have "tar") { tar -xf $bzip -C $PortableDir } else {
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [IO.Compression.ZipFile]::ExtractToDirectory($bzip, $PortableDir)
    }
    if (-not (Test-Path $PortableExe)) { throw "Blender was not unpacked to $PortableExe" }
    Remove-Item -LiteralPath $bzip
}
$Blender = $null
foreach ($p in $cands) {
    if ($p -and (Test-Path $p)) {
        $v = BlenderVersion $p
        if ($v -and $v -ge [version]"5.1") { $Blender = $p; break }
    }
}
if (-not $Blender -and -not $ListBlender) {
    WingetInstall "BlenderFoundation.Blender" "Blender"
    $Blender = Get-ChildItem "C:\Program Files\Blender Foundation\Blender*\blender.exe" | Sort-Object FullName -Descending |
        Select-Object -First 1 -ExpandProperty FullName
}
$changes = "two add-ons (Blender Lab MCP and Home Planner) and these preferences: Allow Online Access on, MCP port $Port, MCP starts with Blender"
if ($ListBlender) {
    $cands | Where-Object { $_ -and (Test-Path $_) } | Select-Object -Unique |
        ForEach-Object { Write-Host ("{0,-6} {1}" -f (BlenderVersion $_), $_) }
    $none = "none found (use -PortableBlender for a Blender in $PortableDir without admin rights, or -InstallMissing for winget)"
    Write-Host ("Would use: " + $(if ($PortableBlender) { "$PortableExe (downloaded if missing)" } elseif ($Blender) { $Blender } else { $none }))
    Write-Host "It would get $changes."
    exit 0
}
$summary.blender = "$Blender ($(BlenderVersion $Blender))"
Write-Host $summary.blender
Write-Host "This Blender gets $changes."

# 2. Git and Python --------------------------------------------------------------------
Step "Python 3.10+"
# Prefer Blender's own Python (always there, has venv and pip), then a system Python.
$Py = $null
$tries = @()
$bpy = Get-ChildItem (Split-Path $Blender) -Filter python.exe -Recurse -Depth 3 -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -match "\\python\\bin\\python\.exe$" } | Select-Object -First 1
if ($bpy) { $tries += , @($bpy.FullName) }
$tries += , @("py", "-3.12")
$tries += , @("py", "-3")
$tries += , @("python")
foreach ($try in $tries) {
    if (-not ((Test-Path $try[0]) -or (Have $try[0]))) { continue }
    $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    $ver = & $try[0] $try[1..9] -c "import sys, venv, ensurepip; print('%d.%d' % sys.version_info[:2])" 2>$null
    $code = $LASTEXITCODE
    $ErrorActionPreference = $old
    if ($code -eq 0 -and $ver -and [version]$ver -ge [version]"3.10") { $Py = $try; break }
}
if (-not $Py) {
    WingetInstall "Python.Python.3.12" "Python 3.12"
    $Py = @("py", "-3.12")
}
$summary.python = ($Py -join " ")
Write-Host $summary.python

# 3. Blender Lab MCP server (blmcp), pinned ----------------------------------------------
Step "Blender Lab MCP server (blmcp)"
New-Item -ItemType Directory -Force $ToolsDir | Out-Null
$Src = Join-Path $ToolsDir "blender-mcp-source"
$marker = Join-Path $Src ".hp_source"
if (Test-Path (Join-Path $Src ".git")) {
    # An older setup cloned it with Git: keep using Git there.
    git -C $Src fetch --quiet origin
    git -C $Src -c advice.detachedHead=false checkout --quiet $McpCommit
} elseif (-not ((Test-Path $marker) -and ((Get-Content $marker -Raw).Trim() -eq $McpCommit))) {
    # The source archive of the pinned commit, checksum checked. No Git needed.
    $arc = Join-Path $ToolsDir "blender_mcp-$($McpCommit.Substring(0,7)).zip"
    $ProgressPreference = "SilentlyContinue"
    if (-not (Test-Path $arc)) { Invoke-WebRequest $McpArchive -OutFile $arc -UseBasicParsing }
    if ((Get-FileHash $arc -Algorithm SHA256).Hash.ToLower() -ne $McpArchiveSha) {
        Remove-Item -LiteralPath $arc; throw "The MCP server archive has the wrong checksum"
    }
    $tmp = Join-Path $ToolsDir "blender-mcp-unpack"
    if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp }
    Expand-Archive -LiteralPath $arc -DestinationPath $tmp
    New-Item -ItemType Directory -Force $Src | Out-Null
    Copy-Item -Path (Join-Path $tmp "blender_mcp\*") -Destination $Src -Recurse -Force
    Remove-Item -Recurse -Force $tmp
    [IO.File]::WriteAllText($marker, $McpCommit)
}
$Venv = Join-Path $Src ".venv"
$VenvPy = Join-Path $Venv "Scripts\python.exe"
if (-not (Test-Path $VenvPy)) { & $Py[0] $Py[1..9] -m venv $Venv }
& $VenvPy -m pip install --quiet --disable-pip-version-check -e (Join-Path $Src "mcp")
& $VenvPy -c "import blmcp" 2>$null
if ($LASTEXITCODE -ne 0) { throw "blmcp did not install" }
$summary.mcp_server = "$VenvPy -m blmcp (commit $($McpCommit.Substring(0,7)))"

# 4. Blender Lab MCP add-on ----------------------------------------------------------------
# Pinned release zip (checksum checked), installed into Blender's own "lab.blender.org"
# repository, so the add-on is bl_ext.lab_blender_org.mcp exactly as when installed from
# Blender's extension browser.
Step "Blender Lab MCP add-on (lab.blender.org, v1.0.0)"
$prefsPy = Join-Path $PSScriptRoot "blender_prefs.py"
RunBlender @("-b", "--python-exit-code", "1", "--python", $prefsPy, "--", "repo") | Out-Null
$list = RunBlender @("-c", "extension", "list") | Out-String
if ($list -notmatch "\(id=lab_blender_org\)") {   # Blender 5.3+ ships this repository already
    RunBlender @("-c", "extension", "repo-add", "--name", "lab.blender.org", "--url", "https://lab.blender.org/", "lab_blender_org") | Out-Null
}
$extDir = ((RunBlender @("-b", "--factory-startup", "--python-expr", "import bpy; print(chr(69)+chr(88)+chr(84), bpy.utils.user_resource(chr(69)+chr(88)+chr(84)+chr(69)+chr(78)+chr(83)+chr(73)+chr(79)+chr(78)+chr(83)))") |
    Where-Object { $_ -match "^EXT " }) -replace "^EXT ", "").Trim()
if ($extDir -and (Test-Path (Join-Path $extDir "lab_blender_org\mcp\blender_manifest.toml"))) {
    Write-Host "already installed"
} else {
    $zip = Join-Path $ToolsDir "mcp-1.0.0.zip"
    if (-not (Test-Path $zip)) { Invoke-WebRequest $McpZip -OutFile $zip -UseBasicParsing }
    if ((Get-FileHash $zip -Algorithm SHA256).Hash.ToLower() -ne $McpZipSha) {
        Remove-Item -LiteralPath $zip; throw "MCP add-on zip has the wrong checksum"
    }
    RunBlender @("-c", "extension", "install-file", "-r", "lab_blender_org", $zip) | Out-Null
}

# 5. Home Planner add-on -------------------------------------------------------------------
Step "Home Planner add-on"
$dist = Join-Path $Repo "dist"
New-Item -ItemType Directory -Force $dist | Out-Null
RunBlender @("--factory-startup", "-c", "extension", "build", "--source-dir", (Join-Path $Repo "addon\home_planner"), "--output-dir", $dist) | Out-Null
$hpzip = Get-ChildItem $dist -Filter "home_planner-*.zip" | Sort-Object LastWriteTime -Descending | Select-Object -First 1
RunBlender @("-c", "extension", "install-file", "-r", "user_default", "-e", $hpzip.FullName) | Out-Null
$commit = ""
if (Have "git") {
    $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    $commit = (git -C $Repo describe --tags --always --dirty 2>$null)
    $ErrorActionPreference = $old
}
$summary.home_planner = if ($commit) { "$($hpzip.Name) ($commit)" } else { $hpzip.Name }

# 6. Preferences: enable add-ons, MCP port and auto start ----------------------------------------
Step "Enable add-ons; MCP port $Port, start with Blender"
$out = RunBlender @("-b", "--python-exit-code", "1", "--python", $prefsPy, "--", "addons", "$Port") | Out-String
if ($out -notmatch "HP_OK") { throw "Could not set the preferences:`n$out" }
$summary.addons = (($out -split "`n" | Where-Object { $_ -match "HP_OK" }) -replace "HP_OK ", "").Trim()
if ($summary.addons -notmatch "online_access True") { throw "Allow Online Access is still off: the MCP add-on would not start.`n$out" }

# 7. Chat client ------------------------------------------------------------------------------
Step "Register the MCP server in the chat client ($Client)"
$envs = @{ BLENDER_MCP_HOST = "127.0.0.1"; BLENDER_MCP_PORT = "$Port"; BLENDER_PATH = $Blender }
switch ($Client) {
    "claude-code" {
        # The Claude desktop app does not put 'claude' on PATH: look in the usual places too.
        $claude = (Get-Command claude -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty Source)
        if (-not $claude) {
            $claude = @((Join-Path $env:USERPROFILE ".local\bin\claude.exe"), (Join-Path $env:APPDATA "npm\claude.cmd"),
                        (Join-Path $env:LOCALAPPDATA "Programs\claude\claude.exe")) |
                Where-Object { Test-Path $_ } | Select-Object -First 1
        }
        if (-not $claude) {   # the Claude desktop app keeps its own copy here
            $claude = Get-ChildItem (Join-Path $env:LOCALAPPDATA "Claude-Data\*\claude-code\*\*\claude.exe") -ErrorAction SilentlyContinue |
                Sort-Object LastWriteTime -Descending | Select-Object -First 1 -ExpandProperty FullName
        }
        # Two connections: blender-1 reaches the first Blender window (port $Port), blender-2 a
        # second one (Home Planner moves a second window to the next port by itself).
        $conns = [ordered]@{ "blender-1" = $Port; "blender-2" = $Port + 1 }
        $cmd = ($conns.GetEnumerator() | ForEach-Object {
            "claude mcp add $($_.Key) --scope user -e BLENDER_MCP_HOST=127.0.0.1 -e BLENDER_MCP_PORT=$($_.Value) " +
            "-e `"BLENDER_PATH=$Blender`" -- `"$VenvPy`" -m blmcp" }) -join "`n"
        if ($claude) {
            $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
            $ok = $true
            & $claude mcp remove blender --scope user 2>$null | Out-Null     # the single connection of v0.11 and older
            foreach ($c in $conns.GetEnumerator()) {
                & $claude mcp remove $c.Key --scope user 2>$null | Out-Null
                & $claude mcp add $c.Key --scope user -e "BLENDER_MCP_HOST=127.0.0.1" -e "BLENDER_MCP_PORT=$($c.Value)" `
                    -e "BLENDER_PATH=$Blender" -- $VenvPy -m blmcp
                $ok = $ok -and ($LASTEXITCODE -eq 0)
            }
            $ErrorActionPreference = $old
            $summary.client = if ($ok) { "Claude Code (user scope): blender-1 (port $Port), blender-2 (port $($Port + 1))" } else { "NOT DONE: 'claude mcp add' failed. Run:`n$cmd" }
        } else {
            Write-Host "The 'claude' command was not found. Still to do, in a terminal where 'claude' works:" -ForegroundColor Yellow
            Write-Host $cmd
            $summary.client = "NOT DONE: claude was not found. Run: $cmd"
        }
    }
}
if ($Client -eq "codex") {
    $snippet = (@(1, 2) | ForEach-Object { @"
[mcp_servers.blender-$_]
command = '$($VenvPy -replace '\\','/')'
args = ["-m", "blmcp"]
startup_timeout_sec = 60
tool_timeout_sec = 300

[mcp_servers.blender-$_.env]
BLENDER_MCP_HOST = "127.0.0.1"
BLENDER_MCP_PORT = "$($Port + $_ - 1)"
BLENDER_PATH = '$($Blender -replace '\\','/')'
"@ }) -join "`n`n"
    Write-Host "Add this to $env:USERPROFILE\.codex\config.toml:" ; Write-Host $snippet
    $summary.client = "Codex: snippet printed, add it to config.toml"
}
if ($Client -eq "claude-desktop") {
    $json = @{ mcpServers = @{ blender = @{ command = $VenvPy; args = @("-m", "blmcp"); env = $envs } } } | ConvertTo-Json -Depth 5
    Write-Host "Merge this into $env:APPDATA\Claude\claude_desktop_config.json:"; Write-Host $json
    $summary.client = "Claude Desktop: snippet printed, merge it into claude_desktop_config.json"
}
if ($Client -eq "none") { $summary.client = "not registered" }

# 8. Check ---------------------------------------------------------------------------------------
Step "Check"
$chk = @"
import bpy, sys
import bl_ext.user_default.home_planner.api as hp
assert 'place_product' in hp.help()
print('HP_CHECK', bpy.app.version_string)
"@
$out = RunBlender @("-b", "--python-exit-code", "1", "--python-expr", $chk) | Out-String
if ($out -notmatch "HP_CHECK") { throw "Home Planner did not load in Blender:`n$out" }
$summary.check = "Home Planner loads in Blender; MCP add-on listens on port $Port when Blender is open"
$summary.blender_command = "& `"$Blender`""
$summary.note = "The MCP server uses this Blender's Python: run setup again after upgrading or moving Blender."
$summary.done = $true
WriteSummary $summary
Write-Host ""
$summary | ConvertTo-Json
