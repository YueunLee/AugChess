[CmdletBinding()]
param(
    [string]$OpenSpielRef = "v2.0.2",
    [switch]$Clean
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

function Invoke-Checked {
    param(
        [Parameter(Mandatory=$true)][string]$Command,
        [Parameter(Mandatory=$true)][string[]]$CmdArgs
    )
    & $Command @CmdArgs
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed with exit code ${LASTEXITCODE}: $Command $($CmdArgs -join ' ')"
    }
}

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

# Keep upstream OpenSpiel's deeply nested paths under a very short root.
# On GitHub-hosted runners RUNNER_TEMP is typically D:\a\_temp; use its
# parent (D:\a) rather than nesting another directory beneath _temp.
# Locally, use a short directory directly under the current user's profile.
$WorkRoot = if (-not [string]::IsNullOrWhiteSpace($env:RUNNER_TEMP)) {
    Join-Path (Split-Path $env:RUNNER_TEMP -Parent) "_acw"
} else {
    Join-Path $HOME ".acw"
}
$LegacyWorkRoot = Join-Path $RepoRoot ".build-windows-portable"
$OpenSpielRoot = Join-Path $WorkRoot "os"
$OpenSpielSource = Join-Path $OpenSpielRoot "open_spiel"
$OpenSpielCMakeLists = Join-Path $OpenSpielSource "python\CMakeLists.txt"
$CMakeBuild = Join-Path $WorkRoot "cmake"
$BackendDist = Join-Path $RepoRoot "dist\backend"
$NativeCpp = Join-Path $RepoRoot "ai\openspiel\native_cpp"
$NativeSource = Join-Path $NativeCpp "augment_chess_v19_native_pieces.cc"

if ($Clean) {
    foreach ($PathToClean in @($WorkRoot, $LegacyWorkRoot)) {
        if (Test-Path $PathToClean) {
            Remove-Item -Recurse -Force $PathToClean
        }
    }
}
New-Item -ItemType Directory -Force -Path $WorkRoot | Out-Null

if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw "Git is required on the build machine (GitHub Actions runner already includes it)." }
if (-not (Get-Command cmake -ErrorAction SilentlyContinue)) { throw "CMake is required on the build machine (GitHub Actions runner already includes it)." }

Write-Host "[1/7] Preparing CPython and GUI dependencies..."
$Python = (Get-Command python).Source
$PyVersion = & $Python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
if ($PyVersion -ne "3.13") { throw "CPython 3.13 is required; found $PyVersion" }
Invoke-Checked -Command $Python -CmdArgs @("-m", "pip", "install", "--disable-pip-version-check", "--upgrade", "pip")
Invoke-Checked -Command $Python -CmdArgs @("-m", "pip", "install", "--disable-pip-version-check", "-r", (Join-Path $PSScriptRoot "requirements-portable.txt"))

Write-Host "[2/7] Fetching the pinned OpenSpiel source and submodules..."
Write-Host "Using short temporary build root: $WorkRoot"
Write-Host "OpenSpiel checkout path length: $($OpenSpielRoot.Length) characters"
if ($OpenSpielRoot.Length -gt 40) {
    Write-Warning "OpenSpiel root is longer than expected; deeply nested upstream paths may still approach the Windows path limit."
}

# A failed Windows checkout may leave a .git directory behind. Treat the
# checkout as valid only when the CMake source file needed below is present.
$OpenSpielCheckoutComplete = (Test-Path (Join-Path $OpenSpielRoot ".git")) -and
    (Test-Path $OpenSpielCMakeLists)
if (-not $OpenSpielCheckoutComplete) {
    if (Test-Path $OpenSpielRoot) {
        Remove-Item -Recurse -Force $OpenSpielRoot
    }
    New-Item -ItemType Directory -Force -Path (Split-Path $OpenSpielRoot -Parent) | Out-Null

    # core.longpaths enables Git for Windows to use extended-length paths.
    # The short temp root keeps paths compatible with tools that still use
    # the traditional MAX_PATH limit and is especially important for submodules.
    Invoke-Checked -Command git -CmdArgs @(
        "-c", "core.longpaths=true", "clone",
        "--branch", $OpenSpielRef, "--depth", "1",
        "https://github.com/google-deepmind/open_spiel.git", $OpenSpielRoot
    )
}

if (-not (Test-Path $OpenSpielCMakeLists)) {
    throw "OpenSpiel checkout is incomplete: missing $OpenSpielCMakeLists. Re-run with -Clean to discard the partial checkout."
}
Invoke-Checked -Command git -CmdArgs @(
    "-C", $OpenSpielRoot, "-c", "core.longpaths=true",
    "submodule", "update", "--init", "--recursive", "--depth", "1"
)

$PybindRoot = Join-Path $OpenSpielSource "pybind11"
if (-not (Test-Path (Join-Path $PybindRoot "include\pybind11\pybind11.h"))) {
    if (Test-Path $PybindRoot) { Remove-Item -Recurse -Force $PybindRoot }
    Invoke-Checked -Command git -CmdArgs @(
        "-c", "core.longpaths=true", "clone", "--branch", "v2.13.6",
        "--depth", "1", "https://github.com/pybind/pybind11.git", $PybindRoot
    )
}

Write-Host "[3/7] Adding the Native game source to the same pyspiel module..."
$PythonCMake = Join-Path $OpenSpielSource "python\CMakeLists.txt"
$CMakeText = Get-Content -Raw -Path $PythonCMake
$Marker = 'add_library(pyspiel MODULE ${PYTHON_BINDINGS} ${OPEN_SPIEL_OBJECTS})'
$PatchMarker = "# AUGMENT_CHESS_NATIVE_SOURCE_V060"
if (-not $CMakeText.Contains($PatchMarker)) {
    if (-not $CMakeText.Contains($Marker)) { throw "Could not locate pyspiel target in $PythonCMake" }
    $NativeSourceCMake = $NativeSource.Replace('\', '/')
    $Injected = $Marker + "`r`n" + $PatchMarker + "`r`n" + 'target_sources(pyspiel PRIVATE [=[' + $NativeSourceCMake + ']=])'
    $CMakeText = $CMakeText.Replace($Marker, $Injected)
    Set-Content -Path $PythonCMake -Value $CMakeText -Encoding utf8
}

Write-Host "[4/7] Building the Windows pyspiel.pyd with the Native game statically registered..."
$env:BUILD_TYPE = "Portable" # Avoid POSIX-only -O flags in upstream CMake's BUILD_TYPE presets.
$env:OPEN_SPIEL_BUILD_WITH_PYTHON = "ON"
$env:OPEN_SPIEL_ENABLE_JAX = "OFF"
$env:OPEN_SPIEL_ENABLE_PYTORCH = "OFF"
$env:OPEN_SPIEL_ENABLE_PYTHON_MISC = "OFF"
$CMakeArgs = @(
    "-S", $OpenSpielSource, "-B", $CMakeBuild, "-A", "x64",
    "-DPython3_EXECUTABLE=$Python",
    "-DOPEN_SPIEL_BUILD_WITH_PYTHON=ON",
    "-DOPEN_SPIEL_ENABLE_JAX=OFF",
    "-DOPEN_SPIEL_ENABLE_PYTORCH=OFF",
    "-DOPEN_SPIEL_ENABLE_PYTHON_MISC=OFF",
    "-DOPEN_SPIEL_BUILD_WITH_HANABI=OFF",
    "-DOPEN_SPIEL_BUILD_WITH_ACPC=OFF",
    "-DOPEN_SPIEL_BUILD_WITH_XINXIN=OFF",
    "-DOPEN_SPIEL_BUILD_WITH_ROSHAMBO=OFF",
    "-DOPEN_SPIEL_BUILD_WITH_GAMUT=OFF",
    "-DOPEN_SPIEL_BUILD_WITH_ORTOOLS=OFF"
)
Invoke-Checked -Command cmake -CmdArgs $CMakeArgs
Invoke-Checked -Command cmake -CmdArgs @("--build", $CMakeBuild, "--config", "Release", "--target", "pyspiel", "--parallel")

$BuiltPyspiel = Get-ChildItem -Path $CMakeBuild -Filter "pyspiel.pyd" -Recurse | Select-Object -First 1
if (-not $BuiltPyspiel) { throw "CMake completed but pyspiel.pyd was not found under $CMakeBuild" }
$SitePackages = (& $Python -c "import sysconfig; print(sysconfig.get_paths()['platlib'])").Trim()
Get-ChildItem -Path $SitePackages -Filter "pyspiel*.pyd" -ErrorAction SilentlyContinue | Remove-Item -Force
Copy-Item -Force $BuiltPyspiel.FullName (Join-Path $SitePackages "pyspiel.pyd")

Write-Host "[5/7] Verifying the Native game registration and initial state..."
$Smoke = @'
import pyspiel
name = "augment_chess_v19_native_large_effects_dev"
registered = set(pyspiel.registered_names())
assert name in registered, f"Native game not registered; got {len(registered)} game names"
game = pyspiel.load_game(name)
state = game.new_initial_state()
assert len(state.legal_actions()) == 20, len(state.legal_actions())
print("Windows pyspiel Native smoke: PASS")
print("Game:", game.get_type().short_name)
print("Initial legal actions:", len(state.legal_actions()))
'@
$SmokeFile = Join-Path $WorkRoot "smoke_native_windows.py"
Set-Content -Path $SmokeFile -Value $Smoke -Encoding utf8
Invoke-Checked -Command $Python -CmdArgs @($SmokeFile)

Write-Host "[6/7] Freezing the Python backend and GUI resources..."
if (Test-Path $BackendDist) { Remove-Item -Recurse -Force $BackendDist }
New-Item -ItemType Directory -Force -Path $BackendDist | Out-Null
$PyInstallerArgs = @(
    "--noconfirm", "--clean", "--onefile", "--console",
    "--name", "AugmentChessNativeBackend",
    "--distpath", $BackendDist,
    "--workpath", (Join-Path $WorkRoot "pyinstaller-work"),
    "--specpath", $WorkRoot,
    "--paths", $NativeCpp,
    "--hidden-import", "load_native_large_effects_dev",
    "--hidden-import", "pyspiel",
    "--collect-all", "numpy",
    "--add-data", ((Join-Path $RepoRoot "index.html") + ";."),
    "--add-data", ((Join-Path $RepoRoot "src") + ";src"),
    "--add-data", ((Join-Path $RepoRoot "assets") + ";assets"),
    "--add-data", ((Join-Path $NativeCpp "load_native_large_effects_dev.py") + ";ai\openspiel\native_cpp"),
    (Join-Path $RepoRoot "tools\native_gui_server.py")
)
Invoke-Checked -Command $Python -CmdArgs (@("-m", "PyInstaller") + $PyInstallerArgs)

Write-Host "[6b/7] Smoke-testing the frozen backend HTTP API..."
$BackendExe = Join-Path $BackendDist "AugmentChessNativeBackend.exe"
$LogOut = Join-Path $WorkRoot "backend-smoke.stdout.log"
$LogErr = Join-Path $WorkRoot "backend-smoke.stderr.log"
$PortListener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 0)
$PortListener.Start()
$BackendPort = ([System.Net.IPEndPoint]$PortListener.LocalEndpoint).Port
$PortListener.Stop()
$BackendProcess = $null
try {
    $BackendProcess = Start-Process -FilePath $BackendExe -ArgumentList @([string]$BackendPort) `
        -PassThru -WindowStyle Hidden -RedirectStandardOutput $LogOut -RedirectStandardError $LogErr
    $Health = $null
    for ($Attempt = 0; $Attempt -lt 180; $Attempt++) {
        if ($BackendProcess.HasExited) { throw "Frozen backend exited with code $($BackendProcess.ExitCode)." }
        try {
            $Health = Invoke-RestMethod -Uri "http://127.0.0.1:$BackendPort/api/health" -TimeoutSec 2
            if ($Health.ok) { break }
        } catch { Start-Sleep -Milliseconds 500 }
    }
    if (-not $Health -or -not $Health.ok) { throw "Frozen backend health endpoint did not become ready." }
    if ($Health.game -ne "augment_chess_v19_native_large_effects_dev") { throw "Unexpected Native game name in backend health response." }
    $Page = Invoke-WebRequest -Uri "http://127.0.0.1:$BackendPort/" -UseBasicParsing -TimeoutSec 10
    if ($Page.StatusCode -ne 200 -or $Page.Content -notmatch "native-app") { throw "Frozen GUI index page did not load correctly." }
    $Meta = Invoke-RestMethod -Uri "http://127.0.0.1:$BackendPort/api/meta" -TimeoutSec 10
    if (-not $Meta.cards -or $Meta.cards.Count -lt 1) { throw "Frozen card catalog was not loaded." }
    Write-Host "Frozen backend HTTP smoke: PASS (health, index, catalog)" -ForegroundColor Green
} finally {
    if ($BackendProcess -and -not $BackendProcess.HasExited) { Stop-Process -Id $BackendProcess.Id -Force }
}

Write-Host "[7/7] Building the single-file Electron portable application..."
$Shell = Join-Path $PSScriptRoot "desktop-shell"
Push-Location $Shell
try {
    Invoke-Checked -Command npm -CmdArgs @("install", "--no-audit", "--no-fund")
    Invoke-Checked -Command npm -CmdArgs @("run", "dist:win")
} finally {
    Pop-Location
}

$PortableExe = Join-Path $RepoRoot "release\AugmentChess-Native-Portable.exe"
if (-not (Test-Path $PortableExe)) {
    $PortableExe = Get-ChildItem (Join-Path $RepoRoot "release") -Filter "*.exe" -Recurse | Select-Object -First 1 -ExpandProperty FullName
}
if (-not $PortableExe -or -not (Test-Path $PortableExe)) { throw "Portable executable was not generated." }
Write-Host ""
Write-Host "SUCCESS: $PortableExe" -ForegroundColor Green
