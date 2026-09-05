# build_all.ps1
# One-shot build for the whole HIDController project (Release|x64 only).
#
# Stage 1  hid-lib     MSBuild hid_controller.sln  -> hid-lib\build\Release\{dll,lib}
# Stage 2  hid-py      python setup.py build_ext --inplace
#                      -> hid-py\hid_controller\{hid_send,raw_input}.*.pyd + hid_controller.dll
# Stage 3  verify      import both modules and call query-only functions
#
# Usage:
#   .\build_all.ps1                 # all three stages
#   .\build_all.ps1 -SkipLib        # skip stage 1 (reuse existing hid-lib output)
#   .\build_all.ps1 -SkipPy         # skip stage 2 (C++ library only)
#   .\build_all.ps1 -SkipVerify     # skip stage 3
#   .\build_all.ps1 -SkipLib -SkipPy   # verify an already-built tree only
#
# Notes:
#   * Debug is never built. The solution keeps a Debug|x64 entry; do not use it.
#   * Stage order must not be reversed: hid-py\CMakeLists.txt FATAL_ERRORs when
#     hid_controller.lib / .dll are missing from hid-lib\build\Release.
#   * Stage 3 never runs the test executables and never calls begin_key_intercept.
#     See the "Verification boundary" note printed by the script.

[CmdletBinding()]
param(
    [switch]$SkipLib,
    [switch]$SkipPy,
    [switch]$SkipVerify
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$LibDir   = Join-Path $RepoRoot 'hid-lib'
$PyDir    = Join-Path $RepoRoot 'hid-py'
$LibOut   = Join-Path $LibDir 'build\Release'
$PkgDir   = Join-Path $PyDir 'hid_controller'

function Write-Stage {
    param([string]$Text)
    Write-Host ''
    Write-Host ('=' * 68) -ForegroundColor Cyan
    Write-Host "  $Text" -ForegroundColor Cyan
    Write-Host ('=' * 68) -ForegroundColor Cyan
}

function Stop-WithError {
    param([string]$Message, [int]$Code = 1)
    Write-Host ''
    Write-Host "BUILD FAILED: $Message" -ForegroundColor Red
    exit $Code
}

# ---------------------------------------------------------------- preflight
Write-Stage 'Stage 0 / preflight'

if (-not (Test-Path -LiteralPath $LibDir)) {
    Stop-WithError "hid-lib directory not found: $LibDir"
}

$msbuild = $null
if (-not $SkipLib) {
    $sln = Join-Path $LibDir 'hid_controller.sln'
    if (-not (Test-Path -LiteralPath $sln)) {
        Stop-WithError "solution not found: $sln"
    }

    # Probe Community / Professional / Enterprise, mirroring
    # hid-lib\src\build_hid_controller.ps1. Do not hardcode a single edition.
    $vsRoot = Join-Path $env:ProgramFiles 'Microsoft Visual Studio\2022'
    foreach ($edition in @('Community', 'Professional', 'Enterprise')) {
        $candidate = Join-Path $vsRoot "$edition\MSBuild\Current\Bin\MSBuild.exe"
        if (Test-Path -LiteralPath $candidate) { $msbuild = $candidate; break }
    }
    if (-not $msbuild) {
        Stop-WithError "MSBuild.exe not found under $vsRoot (probed Community / Professional / Enterprise). Is Visual Studio 2022 installed?"
    }
    Write-Host "MSBuild  : $msbuild"
}

$python = $null
if (-not $SkipPy -or -not $SkipVerify) {
    # Both stage 2 and stage 3 need a working interpreter, so check once up front
    # rather than failing halfway through the C++ build.
    $pythonCmd = Get-Command python -ErrorAction SilentlyContinue
    if (-not $pythonCmd) {
        Stop-WithError 'python not found on PATH, but a stage that needs it is enabled. Re-run with -SkipPy -SkipVerify to build the C++ library only.'
    }
    $python = $pythonCmd.Source
    # Ask for the version on stdout: `python --version` on stderr would trip
    # $ErrorActionPreference='Stop' via a NativeCommandError on some hosts.
    $pyVersion = & $python -c "import sys; print(sys.version.split()[0])"
    if ($LASTEXITCODE -ne 0) {
        Stop-WithError "python failed to report its version (exit $LASTEXITCODE)"
    }
    Write-Host "Python   : $python ($pyVersion)"
}

if (-not $SkipPy) {
    # setup.py resolves cmake through shutil.which(), i.e. the one on PATH.
    $cmakeCmd = Get-Command cmake -ErrorAction SilentlyContinue
    if (-not $cmakeCmd) {
        Stop-WithError 'cmake not found on PATH. hid-py\setup.py resolves cmake via shutil.which().'
    }
    Write-Host "CMake    : $($cmakeCmd.Source)"
}

Write-Host "Repo     : $RepoRoot"
Write-Host "Stages   : lib=$(if ($SkipLib) {'skip'} else {'run'})  py=$(if ($SkipPy) {'skip'} else {'run'})  verify=$(if ($SkipVerify) {'skip'} else {'run'})"

# ------------------------------------------------------- stage 1: hid-lib
if ($SkipLib) {
    Write-Stage 'Stage 1 / hid-lib (Release|x64) -- SKIPPED'
} else {
    Write-Stage 'Stage 1 / hid-lib (Release|x64)'

    # -m is safe: all three test projects carry a <ProjectReference> to
    # hid_controller.vcxproj, so MSBuild derives the build order itself.
    & $msbuild (Join-Path $LibDir 'hid_controller.sln') `
        -p:Configuration=Release `
        -p:Platform=x64 `
        -m `
        -v:minimal
    if ($LASTEXITCODE -ne 0) {
        Stop-WithError "MSBuild exited with code $LASTEXITCODE" $LASTEXITCODE
    }

    foreach ($artifact in @('hid_controller.dll', 'hid_controller.lib')) {
        $path = Join-Path $LibOut $artifact
        if (-not (Test-Path -LiteralPath $path)) {
            Stop-WithError "expected artifact missing after stage 1: $path"
        }
        Write-Host "  OK  $path" -ForegroundColor Green
    }
}

# -------------------------------------------------------- stage 2: hid-py
if ($SkipPy) {
    Write-Stage 'Stage 2 / hid-py extension modules -- SKIPPED'
} else {
    Write-Stage 'Stage 2 / hid-py extension modules'

    # hid-py\CMakeLists.txt hard-fails when these are absent; say so plainly
    # instead of surfacing a raw FATAL_ERROR.
    foreach ($artifact in @('hid_controller.dll', 'hid_controller.lib')) {
        $path = Join-Path $LibOut $artifact
        if (-not (Test-Path -LiteralPath $path)) {
            Stop-WithError "$artifact not found in $LibOut -- run stage 1 first (drop -SkipLib)"
        }
    }

    Push-Location $PyDir
    try {
        & $python setup.py build_ext --inplace
        if ($LASTEXITCODE -ne 0) {
            Stop-WithError "setup.py build_ext exited with code $LASTEXITCODE" $LASTEXITCODE
        }
    } finally {
        Pop-Location
    }

    $pyds = @(Get-ChildItem -LiteralPath $PkgDir -Filter '*.pyd' -ErrorAction SilentlyContinue)
    foreach ($stem in @('hid_send', 'raw_input')) {
        $match = @($pyds | Where-Object { $_.Name -like "$stem.*.pyd" })
        if ($match.Count -eq 0) {
            Stop-WithError "no .pyd produced for '$stem' in $PkgDir"
        }
        Write-Host "  OK  $($match[0].FullName)" -ForegroundColor Green
    }

    $sidecar = Join-Path $PkgDir 'hid_controller.dll'
    if (-not (Test-Path -LiteralPath $sidecar)) {
        Stop-WithError "hid_controller.dll was not copied beside the .pyd files in $PkgDir"
    }
    Write-Host "  OK  $sidecar" -ForegroundColor Green
}

# ------------------------------------------------------- stage 3: verify
if ($SkipVerify) {
    Write-Stage 'Stage 3 / verification -- SKIPPED'
} else {
    Write-Stage 'Stage 3 / verification (query-only, no synthetic input)'

    # Query-only by design. Never run the test .exe files (they really move the
    # mouse and hijack the desktop) and never call begin_key_intercept (it installs
    # a WH_KEYBOARD_LL hook that swallows every physical key; missing the teardown
    # would lock the user out of their keyboard).
    $verifyScript = @'
import sys

sys.path.insert(0, ".")
import hid_controller
import hid_controller.hid_send
import hid_controller.raw_input

checks = []

checks.append(("get_version", hid_controller.get_version()))
checks.append(("is_tracking", hid_controller.is_tracking()))
checks.append(("get_mouse_delta", hid_controller.get_mouse_delta()))
checks.append(("get_pressed_keys", hid_controller.get_pressed_keys()))
checks.append(("get_mouse_move_coefficient", hid_controller.get_mouse_move_coefficient()))

key_map = hid_controller.get_key_code_map()
button_map = hid_controller.get_mouse_button_map()
checks.append(("get_key_code_map", "%d entries" % len(key_map)))
checks.append(("get_mouse_button_map", "%d entries" % len(button_map)))

# Enum construction exercises both maps end to end.
checks.append(("KeyCode", "%d members" % len(list(hid_controller.KeyCode))))
checks.append(("MouseButton", "%d members" % len(list(hid_controller.MouseButton))))

for name, value in checks:
    print("  %-28s -> %r" % (name, value))

if not key_map:
    raise SystemExit("get_key_code_map() returned an empty map")
if not button_map:
    raise SystemExit("get_mouse_button_map() returned an empty map")

print("")
print("  imported hid_send  : %s" % hid_controller.hid_send.__file__)
print("  imported raw_input : %s" % hid_controller.raw_input.__file__)
'@

    Push-Location $PyDir
    try {
        # Write the snippet to a temp file instead of passing it to `python -c`:
        # Windows PowerShell mangles quoting when forwarding a multi-line argument
        # to a native command, which would corrupt the source before Python sees it.
        $verifyFile = Join-Path ([System.IO.Path]::GetTempPath()) "hidctl_verify_$PID.py"
        Set-Content -LiteralPath $verifyFile -Value $verifyScript -Encoding UTF8
        try {
            & $python $verifyFile
            if ($LASTEXITCODE -ne 0) {
                Stop-WithError "verification exited with code $LASTEXITCODE" $LASTEXITCODE
            }
        } finally {
            Remove-Item -LiteralPath $verifyFile -Force -ErrorAction SilentlyContinue
        }
    } finally {
        Pop-Location
    }

    Write-Host ''
    Write-Host 'Verification boundary -- read before trusting this result:' -ForegroundColor Yellow
    Write-Host '  This stage proves only that the modules import, that the exports resolve,' -ForegroundColor Yellow
    Write-Host '  and that these calls do not crash. It does NOT prove the values are correct.' -ForegroundColor Yellow
    Write-Host '  With nobody touching the machine get_mouse_delta() is always (0, 0) and' -ForegroundColor Yellow
    Write-Host '  get_pressed_keys() is always []; both would look identical if tracking were' -ForegroundColor Yellow
    Write-Host '  broken. Input-sending and interception paths are deliberately NOT exercised.' -ForegroundColor Yellow
}

Write-Host ''
Write-Host ('=' * 68) -ForegroundColor Green
Write-Host '  BUILD OK' -ForegroundColor Green
Write-Host ('=' * 68) -ForegroundColor Green
Write-Host ''
Write-Host 'Artifacts:'
Write-Host "  $LibOut\hid_controller.dll"
Write-Host "  $LibOut\hid_controller.lib"
Write-Host "  $PkgDir\hid_send.<abi>.pyd"
Write-Host "  $PkgDir\raw_input.<abi>.pyd"
Write-Host "  $PkgDir\hid_controller.dll"
exit 0
