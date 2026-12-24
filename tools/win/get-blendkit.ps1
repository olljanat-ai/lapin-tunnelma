# Downloads one FREE model or material from Blendkit into blender/<scene>/assets. No account or key is used.
# Example: ./tools/win/get-blendkit.ps1 70107363-38cd-445d-a501-246d71337f2d campfire birch_1
param(
    [Parameter(Mandatory = $true)][guid]$AssetId,
    [Parameter(Mandatory = $true)][ValidatePattern('^[a-z0-9_]+$')][string]$Scene,
    [Parameter(Mandatory = $true)][ValidatePattern('^[A-Za-z0-9_]+$')][string]$Name
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$agent = 'LapinTunnelma/1.0'
$maxBytes = 300MB

function Assert-Address([string]$Address, [string[]]$Hosts) {
    $u = [uri]$Address
    if ($u.Scheme -ne 'https' -or $Hosts -notcontains $u.Host) { throw "Address is not allowed: $($u.Host)" }
}

$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$sceneDir = Join-Path $root "blender/$Scene"
if (-not (Test-Path -LiteralPath $sceneDir -PathType Container)) { throw "No such scene: $Scene" }
$dir = Join-Path $sceneDir 'assets'
$target = Join-Path $dir "$Name.blend"
if (Test-Path -LiteralPath $target) { throw "The file is already there: $target" }

$search = "https://www.blenderkit.com/api/v1/search/?query=asset_base_id:$AssetId"
$found = @((Invoke-RestMethod -Uri $search -MaximumRedirection 0 -UserAgent $agent).results)
if ($found.Count -ne 1 -or $found[0].assetBaseId -ne "$AssetId") { throw "Asset was not found: $AssetId" }
$asset = $found[0]
if (-not $asset.isFree) { throw "'$($asset.name)' is not free. Only free assets are allowed." }
if (@('model', 'material') -notcontains $asset.assetType) { throw "Type is not allowed: $($asset.assetType)" }
if (@('royalty_free', 'cc_zero') -notcontains $asset.license) { throw "Unknown license: $($asset.license)" }

$file = @($asset.files | Where-Object { $_.fileType -eq 'blend' })[0]
if (-not $file) { throw 'The asset has no .blend file.' }
if ($file.fileUploadSize -gt $maxBytes) { throw "The file is too large: $($file.fileUploadSize) bytes" }

Assert-Address $file.downloadUrl @('www.blenderkit.com', 'www.blendkit.com')
$link = (Invoke-RestMethod -Uri "$($file.downloadUrl)?scene_uuid=$([guid]::NewGuid())" -MaximumRedirection 0 -UserAgent $agent).filePath
Assert-Address $link @('assets.blendkit.com', 'assets.blenderkit.com')

New-Item -ItemType Directory -Force -Path $dir | Out-Null
$part = "$target.part"
try {
    Invoke-WebRequest -Uri $link -OutFile $part -MaximumRedirection 0 -UseBasicParsing -UserAgent $agent
    $size = (Get-Item -LiteralPath $part).Length
    if ($size -ne $file.fileUploadSize) { throw "Wrong size: $size, expected $($file.fileUploadSize)" }
    Move-Item -LiteralPath $part -Destination $target
} finally {
    if (Test-Path -LiteralPath $part) { Remove-Item -LiteralPath $part }
}

# Everything needed for docs/ASSETS.md and docs/CREDITS.md
[pscustomobject]@{
    File    = $target
    Name    = $asset.name
    Author  = "$($asset.author.fullName)".Trim()
    License = $asset.license
    Bytes   = $size
    Page    = "https://www.blendkit.com/asset-gallery-detail/$AssetId/"
} | Format-List
