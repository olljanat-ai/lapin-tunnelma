# Runs a Blender Python script from the blender folder, in the background, on the RTX card.
# Example: ./tools/win/blender.ps1 blender/campfire/scene.py --frame 1
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$scripts = (Join-Path $root 'blender') + [IO.Path]::DirectorySeparatorChar

if ($args.Count -lt 1) { throw 'Usage: ./tools/win/blender.ps1 blender/<scene>/scene.py [options]' }
$script = [IO.Path]::GetFullPath((Join-Path $root ([string]$args[0])))
if (-not $script.StartsWith($scripts, [StringComparison]::OrdinalIgnoreCase) -or
    [IO.Path]::GetExtension($script) -ne '.py' -or -not (Test-Path -LiteralPath $script)) {
    throw "Not a Python script in the blender folder: $script"
}

$blender = Get-ChildItem "$env:ProgramFiles\Blender Foundation\Blender *\blender.exe" -ErrorAction SilentlyContinue |
    Sort-Object { [version]($_.Directory.Name -replace '[^0-9.]', '') } -Descending |
    Select-Object -First 1
if (-not $blender) { throw 'Blender was not found in Program Files.' }

$rest = @()
if ($args.Count -gt 1) { $rest = $args[1..($args.Count - 1)] }
$gpu = Join-Path $PSScriptRoot 'gpu.py'

Set-Location $root
$ErrorActionPreference = 'Continue'
& $blender.FullName --background --factory-startup --disable-autoexec --offline-mode `
    --python-exit-code 1 --python $gpu --python $script -- @rest
exit $LASTEXITCODE
