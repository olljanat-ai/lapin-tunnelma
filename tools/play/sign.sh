#!/bin/bash
# Signs an app bundle with the upload key. Used by the workflow release.yml: see docs/RELEASE.md.
# Usage: KEYSTORE_BASE64=... KEYSTORE_PASSWORD=... sign.sh unsigned.aab signed.aab
set -euo pipefail
: "${KEYSTORE_BASE64:?The secret UPLOAD_KEYSTORE_BASE64 is missing. See docs/RELEASE.md}"
: "${KEYSTORE_PASSWORD:?The secret UPLOAD_KEYSTORE_PASSWORD is missing. See docs/RELEASE.md}"
export KEYSTORE_PASSWORD
umask 077
key=$(mktemp)
trap 'rm -f "$key"' EXIT
base64 -d <<< "$KEYSTORE_BASE64" > "$key"

# jarsigner lists every file, so its text is shown only when it fails.
log=$(jarsigner -keystore "$key" -storetype PKCS12 -storepass:env KEYSTORE_PASSWORD \
    -sigalg SHA256withRSA -digestalg SHA-256 -signedjar "$2" "$1" upload) || { echo "$log" >&2; exit 1; }
# jarsigner ends without an error for an unsigned file too, so its text is checked.
[[ "$(jarsigner -verify "$2")" == *"jar verified."* ]] || { echo "The bundle was not signed." >&2; exit 1; }

echo "Signed $2. Certificate of the upload key:"
keytool -list -v -keystore "$key" -storetype PKCS12 -storepass:env KEYSTORE_PASSWORD -alias upload | grep 'SHA256:'
