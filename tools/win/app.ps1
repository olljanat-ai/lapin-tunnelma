# Builds the TV app and controls it on a TV that you have already paired.
# Example: ./tools/win/app.ps1 build
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('build', 'install', 'start', 'stop', 'log', 'devices', 'connect')]
    [string]$Action,
    [ValidatePattern('^\d{1,3}(\.\d{1,3}){3}:\d{2,5}$')]
    [string]$Address
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
Set-Location $root
$app = 'fi.lapintunnelma.tv'
$apk = Join-Path $root 'app/build/outputs/apk/debug/app-debug.apk'

if (-not $env:ANDROID_HOME) { $env:ANDROID_HOME = Join-Path $env:LOCALAPPDATA 'Android\Sdk' }
if (-not $env:JAVA_HOME) { $env:JAVA_HOME = Join-Path $env:ProgramFiles 'Android\Android Studio\jbr' }
$adb = Join-Path $env:ANDROID_HOME 'platform-tools\adb.exe'
if ($Action -ne 'build' -and -not (Test-Path $adb)) { throw "adb was not found: $adb" }

$ErrorActionPreference = 'Continue'
switch ($Action) {
    'build'   { & (Join-Path $root 'gradlew.bat') assembleDebug }
    'install' { & $adb install -r $apk }
    'start'   { & $adb shell am start -n "$app/fi.lapintunnelma.MainActivity" }
    'stop'    { & $adb shell am force-stop $app }
    'log'     { & $adb logcat -d -t 400 'LapinTunnelma:V' 'AndroidRuntime:E' 'MediaPlayer:W' '*:S' }
    'devices' { & $adb devices }
    'connect' {
        if (-not $Address) { throw 'Give the address of the TV, such as 192.168.1.20:5555' }
        & $adb connect $Address
    }
}
exit $LASTEXITCODE
