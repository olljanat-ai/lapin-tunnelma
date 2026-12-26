#!/bin/sh
# Run after fetching the pinned media. No Android device or SDK required.
set -eu
cd "$(dirname "$0")/.."
classes=build/playback-tests
src=app/src/main/java/fi/lapintunnelma
mkdir -p "$classes"
javac -d "$classes" "$src/Visit.java" "$src/PlaybackTask.java" tools/tests/PlaybackTest.java
java -ea -cp "$classes" fi.lapintunnelma.PlaybackTest
python3 tools/check-loops.py --decode
