#!/bin/bash
# Startup script of a render machine (Ubuntu 24.04). Runs as root at every start: installing the driver
# restarts the machine once. The machine turns itself off at the end, and the workflow deletes it.
set -euo pipefail
WORK=${WORK:-/render}
export HOME=/root PATH=$PATH:/snap/bin DEBIAN_FRONTEND=noninteractive
BLENDER=5.3.1
BLENDER_SHA256=32949925325bb85ee4273ea4c05841aa7abad81c5549c1543409f6824bc182fe

mkdir -p "$WORK"
exec > >(tee -a $WORK/log.txt) 2>&1
setting() { curl -fsS -H "Metadata-Flavor: Google" "http://metadata.google.internal/computeMetadata/v1/instance/attributes/$1"; }
JOB=$(setting job) RUN=$(setting run) N=$(setting number) MACHINES=$(setting machines)
FRAMES=$(setting frames) SAMPLES=$(setting samples) FIRE=$(setting fire) PRESET=$(setting preset)
RUNDIR=$JOB/runs/$RUN
ASSETS=${JOB%/renders/*}/assets/blender

finish() {
  local code=$? state='done'
  # Restarting, or Google is taking the machine back: not finished and not failed.
  [[ $(systemctl is-system-running || true) == stopping ]] && return
  ((code == 0)) || state=failed
  jobs -p | xargs -r kill || true
  sleep 2
  gcloud storage cp $WORK/log.txt "$RUNDIR/$N.log" || true
  echo "$code" | gcloud storage cp - "$RUNDIR/$N.$state" || true
  poweroff
}
trap finish EXIT
snap wait system seed.loaded || true # gcloud is a snap

# --- What is left to do ---
first=${FRAMES%-*} last=${FRAMES#*-}
mkdir -p $WORK/frames
ready=$(gcloud storage ls "$JOB/frames/" 2>/dev/null || true)
is_ready() { grep -q "/$(printf %04d "$1").png$" <<<"$ready"; }
mine=()
count=$((last - first + 1))
for ((i = first + count * (N - 1) / MACHINES; i < first + count * N / MACHINES; i++)); do
  is_ready "$i" || mine+=("$i")
done
echo "Machine $N has ${#mine[@]} frames to render"

if ((${#mine[@]})); then
  # --- NVIDIA driver, with Google's own installer. The complete driver is needed for OptiX ---
  if ! nvidia-smi; then
    [[ ! -e $WORK/driver_installed ]] || { echo "The driver does not work"; exit 1; }
    while fuser -s /var/lib/dpkg/lock-frontend; do sleep 3; done
    curl -fsSo $WORK/cuda_installer.pyz https://storage.googleapis.com/compute-gpu-installation-us/installer/latest/cuda_installer.pyz
    (cd "$WORK" && python3 cuda_installer.pyz install_driver --installation-mode=binary --installation-branch=lts)
    # The installer asks for a restart after its first half. This script then begins again.
    sleep 20
    [[ $(systemctl is-system-running || true) != stopping ]] || exit 0
    touch $WORK/driver_installed
    nvidia-smi || { reboot; sleep 300; }
  fi

  # --- Blender, the scene and its files ---
  apt-get -o DPkg::Lock::Timeout=300 install -yq libxrender1 libxxf86vm1 libxfixes3 libxi6 libxkbcommon0 libsm6 libice6 libgl1 libegl1
  curl -fsSo $WORK/blender.tar.xz "https://download.blender.org/release/Blender${BLENDER%.*}/blender-$BLENDER-linux-x64.tar.xz"
  echo "$BLENDER_SHA256  $WORK/blender.tar.xz" | sha256sum -c
  mkdir -p $WORK/blender $WORK/repo
  tar -xf $WORK/blender.tar.xz -C $WORK/blender --strip-components=1
  gcloud storage cp "$RUNDIR/code.tar.gz" $WORK/
  tar -xzf $WORK/code.tar.gz -C $WORK/repo
  mkdir -p $WORK/repo/blender/{campfire/assets,campfire/cache,shared/assets/spruces}
  cd $WORK/repo/blender
  gcloud storage rsync -r --no-user-output-enabled "$ASSETS/campfire/assets" campfire/assets
  gcloud storage rsync -r --no-user-output-enabled "$ASSETS/shared/assets/spruces" shared/assets/spruces
  gcloud storage cp "$ASSETS/campfire/cache/firewood.blend" campfire/cache/
  mkdir -p "campfire/cache/$FIRE/data"
  gcloud storage rsync -r --no-user-output-enabled "$ASSETS/campfire/cache/$FIRE/data" "campfire/cache/$FIRE/data"
  cd $WORK/repo

  while sleep 60; do gcloud storage cp $WORK/log.txt "$RUNDIR/$N.log" >/dev/null 2>&1 || true; done &

  # --- Render. The glow and grain are added on the CPU, so two Blenders keep a large card busy ---
  render() {
    $WORK/blender/blender --background --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 \
      --python tools/win/gpu.py --python blender/campfire/scene.py -- --preset "$PRESET" --samples "$SAMPLES" \
      --fire "$FIRE" --loop 900 --out $WORK/frames --frames "$@" 2>&1 |
      while IFS= read -r line; do
        [[ $line == Fra:* ]] || echo "$line"
        # Printed when a picture is complete, with its glow and grain.
        if [[ $line =~ ^Frame\ ([0-9]+):\  ]]; then
          gcloud storage cp --no-user-output-enabled "$WORK/frames/$(printf %04d "${BASH_REMATCH[1]}").png" "$JOB/frames/" </dev/null
        fi
      done
  }
  memory=$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits | head -n 1)
  parts=1
  ((memory < 40000 || ${#mine[@]} < 2)) || parts=2
  pids=()
  for ((k = 0; k < parts; k++)); do
    some=()
    for ((i = k; i < ${#mine[@]}; i += parts)); do some+=("${mine[i]}"); done
    render "${some[@]}" &
    pids+=($!)
  done
  for pid in "${pids[@]}"; do wait "$pid"; done
fi

# --- The machine that sees every frame ready makes the video ---
ready=$(gcloud storage ls "$JOB/frames/")
for ((i = first; i <= last; i++)); do
  is_ready "$i" || { echo "Frame $i is still being rendered on another machine"; exit 0; }
done
gcloud storage rsync --no-user-output-enabled "$JOB/frames" $WORK/frames
apt-get update -q
apt-get -o DPkg::Lock::Timeout=300 install -yq ffmpeg
# Close to lossless: the video of the app is made from this.
ffmpeg -y -hide_banner -nostats -framerate 30 -start_number "$first" -i $WORK/frames/%04d.png -frames:v "$count" \
  -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709" \
  -an -c:v libx264 -profile:v high -preset medium -crf 12 -g 60 -movflags +faststart "$WORK/campfire_$PRESET.mp4"
gcloud storage cp "$WORK/campfire_$PRESET.mp4" "$RUNDIR/"
gcloud storage cp "$WORK/frames/$(printf %04d "$first").png" "$RUNDIR/first.png"
