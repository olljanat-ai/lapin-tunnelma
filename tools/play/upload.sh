#!/bin/bash
# Uploads a signed app bundle to a Google Play track. Used by the workflow release.yml: see docs/RELEASE.md.
# Nothing changes in Google Play before the last call, so a failed run leaves nothing behind.
# Usage: PLAY_TOKEN=... TRACK=tv:qa PUBLISH=false upload.sh signed.aab
set -euo pipefail
host=${PLAY_HOST:-https://androidpublisher.googleapis.com}  # changed only in tests
app=androidpublisher/v3/applications/fi.lapintunnelma.tv
[[ "$TRACK" =~ ^[A-Za-z0-9][A-Za-z0-9:_\ -]*$ ]] || { echo "Not a track name: $TRACK" >&2; exit 1; }
status=draft
[ "$PUBLISH" = true ] && status=completed

# call METHOD PATH [curl options]: prints the answer, or Google's error message and stops.
call() {
    local answer code method=$1 path=$2
    shift 2
    answer=$(curl -sS --connect-timeout 30 --max-time 900 -X "$method" -H "Authorization: Bearer $PLAY_TOKEN" \
        -w '\n%{http_code}' "$@" "$host/$path")
    code=${answer##*$'\n'}
    answer=${answer%$'\n'*}
    if [ "$code" != 200 ]; then
        echo "Google Play answered $code: $(jq -r '.error.message // .' <<< "$answer" 2>/dev/null || echo "$answer")" >&2
        return 1
    fi
    printf '%s' "$answer"
}
json=(-H 'Content-Type: application/json')

edit=$(call POST "$app/edits" "${json[@]}" -d '{}')
edit=$(jq -er .id <<< "$edit")
bundle=$(call POST "upload/$app/edits/$edit/bundles?uploadType=media" -H 'Content-Type: application/octet-stream' -T "$1")
version=$(jq -er .versionCode <<< "$bundle")
echo "Uploaded version code $version"

release=$(jq -n --arg track "$TRACK" --arg status "$status" --arg version "$version" \
    '{track: $track, releases: [{status: $status, versionCodes: [$version]}]}')
call PUT "$app/edits/$edit/tracks/$(jq -rn --arg t "$TRACK" '$t | @uri')" "${json[@]}" -d "$release" > /dev/null
call POST "$app/edits/$edit:commit" "${json[@]}" -d '' > /dev/null
message="Version code $version is in the track $TRACK, status: $status"
echo "$message"
if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then echo "$message" >> "$GITHUB_STEP_SUMMARY"; fi
