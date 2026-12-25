#!/bin/bash
# Runs on the rented machine: "check" installs Blender and tries the graphics card, "render" makes the frames.
set -euo pipefail
WORK=${WORK:-/render}
BLENDER=5.3.1
BLENDER_SHA256=32949925325bb85ee4273ea4c05841aa7abad81c5549c1543409f6824bc182fe
cd "$WORK/repo"
blender=("$WORK/blender/blender" --background --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 --python tools/win/gpu.py)

check() {
  nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader
  if [[ ! -e $WORK/blender/blender ]]; then
    curl -fsSo "$WORK/blender.tar.xz" "https://download.blender.org/release/Blender${BLENDER%.*}/blender-$BLENDER-linux-x64.tar.xz"
    echo "$BLENDER_SHA256  $WORK/blender.tar.xz" | sha256sum -c
    mkdir -p "$WORK/blender"
    tar -xf "$WORK/blender.tar.xz" -C "$WORK/blender" --strip-components=1
  fi
  "${blender[@]}"
}

part() { # frames
  "${blender[@]}" --python blender/campfire/scene.py -- --preset "$PRESET" --samples "$SAMPLES" \
    --fire "$FIRE" --loop 900 --out "$WORK/frames" --frames "$@" 2>&1 |
    while IFS= read -r line; do
      [[ $line == Fra:* ]] || echo "$line"
      # Printed when a picture is complete, with its glow and grain. The copy to GitHub takes only those in done.
      if [[ $line =~ ^Frame\ ([0-9]+):\  ]]; then
        mv "$WORK/frames/$(printf %04d "${BASH_REMATCH[1]}").png" "$WORK/done/"
      fi
    done
}

render() { # frames
  local frames=("$@") memory parts=1 pids=() some i k code=0
  trap '[[ -e $WORK/exit ]] || echo 1 >"$WORK/exit"' EXIT # tells GitHub that nothing is running any more
  mkdir -p "$WORK/frames" "$WORK/done"
  # The glow and grain are added on the CPU, so two Blenders keep a large card busy.
  memory=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits | head -n 1)
  ((memory < 30000 || ${#frames[@]} < 2)) || parts=2
  for ((k = 0; k < parts; k++)); do
    some=()
    for ((i = k; i < ${#frames[@]}; i += parts)); do some+=("${frames[i]}"); done
    part "${some[@]}" &
    pids+=($!)
  done
  for i in "${pids[@]}"; do wait "$i" || code=1; done
  echo "$code" >"$WORK/exit"
}

"$@"
