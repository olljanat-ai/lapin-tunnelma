#!/bin/sh
# Downloads the app's videos from the GitHub Release named in media.version, and checks
# them against media.sha256. Used by GitHub Actions and on Linux or Mac. On Windows: tools/win/media.ps1
set -eu
cd "$(dirname "$0")/.."
raw=app/src/main/res/raw
list="$PWD/media.sha256"
tag=$(tr -d '\r\n ' < media.version)
mkdir -p "$raw"

check() { (cd "$raw" && tr -d '\r' < "$list" | sha256sum -c --quiet -); }

if check >/dev/null 2>&1; then
    echo "Media $tag is already here."
else
    gh release download "$tag" --pattern '*.mp4' --dir "$raw" --clobber
    check || { echo "Media does not match media.sha256." >&2; exit 1; }
    echo "Media $tag downloaded and checked."
fi

# Anything in res/raw goes into the app, so a file that is not on the list is an error.
for f in "$raw"/*; do
    tr -d '\r' < "$list" | grep -qF "  $(basename "$f")" || { echo "Not in media.sha256: $f" >&2; exit 1; }
done

mb=$(du -sm "$raw" | cut -f1)
echo "Media size: $mb MB (Google Play's limit for the app is 200 MB)"
[ "$mb" -le 190 ] || { echo "Too large for the app." >&2; exit 1; }
