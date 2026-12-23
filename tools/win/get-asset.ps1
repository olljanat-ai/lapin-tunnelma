# Downloads a CC0 file from Poly Haven into blender/assets.
# Example: ./tools/win/get-asset.ps1 https://dl.polyhaven.org/file/... textures/snow.exr
param(
    [Parameter(Mandatory = $true)][uri]$Url,
    [Parameter(Mandatory = $true)][string]$OutFile
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$assets = Join-Path $root 'blender/assets'
$assets = [IO.Path]::GetFullPath($assets) + [IO.Path]::DirectorySeparatorChar

if ($Url.Scheme -ne 'https' -or @('dl.polyhaven.org', 'api.polyhaven.com') -notcontains $Url.Host) {
    throw "Only https addresses at dl.polyhaven.org and api.polyhaven.com are allowed: $Url"
}
$target = [IO.Path]::GetFullPath((Join-Path $assets $OutFile))
if (-not $target.StartsWith($assets, [StringComparison]::OrdinalIgnoreCase)) {
    throw "The file must stay inside blender/assets: $target"
}
$types = @('.jpg', '.png', '.exr', '.hdr', '.json', '.blend', '.gltf', '.bin')
if ($types -notcontains [IO.Path]::GetExtension($target).ToLowerInvariant()) {
    throw "File type is not allowed: $target"
}
New-Item -ItemType Directory -Force -Path (Split-Path $target) | Out-Null
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Invoke-WebRequest -Uri $Url -OutFile $target -MaximumRedirection 0 -UseBasicParsing -UserAgent 'LapinTunnelma/1.0'
Get-Item -LiteralPath $target | Select-Object FullName, Length
