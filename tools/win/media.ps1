# Stores the app's videos and sounds in a GitHub Release instead of git.
#   ./tools/win/media.ps1 fetch                   download the media named in media.version
#   ./tools/win/media.ps1 check                   compare app/src/main/res/raw with media.sha256
#   ./tools/win/media.ps1 publish media-v2        upload everything in res/raw as a new release
# A published version is never changed: use a new number every time.
param(
    [Parameter(Mandatory = $true)][ValidateSet('fetch', 'check', 'publish')][string]$Action,
    [ValidatePattern('^media-v\d+$')][string]$Tag
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
Set-Location $root
$raw = Join-Path $root 'app/src/main/res/raw'
$listFile = Join-Path $root 'media.sha256'
$versionFile = Join-Path $root 'media.version'

function Get-List {
    Get-ChildItem -LiteralPath $raw -File | Sort-Object Name | ForEach-Object {
        '{0}  {1}' -f (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLower(), $_.Name
    }
}
function Test-Media {
    if (-not (Test-Path $raw)) { return $false }
    $wanted = (Get-Content $listFile | Where-Object { $_ } | Sort-Object) -join "`n"
    $found = (Get-List | Sort-Object) -join "`n"
    return $wanted -eq $found
}

switch ($Action) {
    'check' {
        if (-not (Test-Media)) { throw 'res/raw does not match media.sha256.' }
        'Media matches media.sha256.'
    }
    'fetch' {
        $version = (Get-Content $versionFile -Raw).Trim()
        New-Item -ItemType Directory -Force $raw | Out-Null
        gh release download $version --dir $raw --clobber
        if ($LASTEXITCODE) { throw "Could not download $version." }
        if (-not (Test-Media)) { throw 'Media does not match media.sha256. Is there an extra file in res/raw?' }
        "Media $version downloaded and checked."
    }
    'publish' {
        if (-not $Tag) { throw 'Give a new version, such as: media.ps1 publish media-v2' }
        $files = @(Get-ChildItem -LiteralPath $raw -File)
        if (-not $files) { throw 'res/raw is empty.' }
        $bad = $files | Where-Object { $_.Name -cnotmatch '^[a-z][a-z0-9_]*\.(mp4|wav)$' }
        if ($bad) { throw "Not allowed in the app: $($bad.Name -join ', '). Use small letters, digits and _." }
        $mb = [math]::Round(($files | Measure-Object Length -Sum).Sum / 1MB)
        if ($mb -gt 190) { throw "Media is $mb MB. Google Play's limit for the app is 200 MB." }

        gh release create $Tag @($files.FullName) --title "Media $($Tag.Substring(6))" --notes 'Videos and sounds for the app build.' --latest=false
        if ($LASTEXITCODE) { throw "Could not publish $Tag. If it already exists, use the next number." }
        # Written only after the upload worked, with Linux line ends for GitHub Actions.
        [IO.File]::WriteAllText($listFile, ((Get-List) -join "`n") + "`n")
        [IO.File]::WriteAllText($versionFile, "$Tag`n")
        "Published $Tag, $mb MB. Now commit media.version and media.sha256."
    }
}
