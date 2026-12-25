#!/bin/bash
# Used by .github/workflows/render-campfire.yml: prepare, watch, remove or result.
# The rented machine gets no keys to Google Cloud or GitHub: this script copies files to it and frames from it.
set -euo pipefail
JOB="gs://$BUCKET/renders/$NAME"
RUNDIR="$JOB/runs/$RUN"
ASSETS="gs://$BUCKET/assets/blender"
LABEL="render-$NAME"
SPRUCES=(N6 T2 T4 Y1 Y2)
EUROPE=AT,BE,BG,CH,CZ,DE,DK,EE,ES,FI,FR,GB,GR,HR,HU,IE,IS,IT,LT,LU,LV,NL,NO,PL,PT,RO,SE,SI,SK
PAUSE=${PAUSE:-60}

stop() { echo "::error::$1"; exit 1; }
exists() { # stops if Google answers anything else than yes or no, such as a missing permission
  local out
  out=$(gcloud storage ls "$1" 2>&1) && return
  grep -q "matched no objects" <<<"$out" && return 1
  echo "$out"
  stop "Google did not let the workflow look for $1: see its answer above. If the bucket was made again, its permissions must be given again too: docs/CLOUD_RENDER.md."
}
machines() { vastai show instances --raw | jq -c --arg label "$LABEL" '.[] | select(.label == $label)'; }

prepare() {
  [[ $NAME =~ ^[a-z][a-z0-9-]{0,40}$ ]] || stop "The name may have small letters, digits and hyphens only."
  [[ $FRAMES =~ ^([1-9][0-9]*)-([1-9][0-9]*)$ ]] || stop "Give the frames as 1-900."
  local first=${BASH_REMATCH[1]} last=${BASH_REMATCH[2]}
  ((first <= last && last <= 900)) || stop "The frames must be between 1 and 900."
  [[ $SAMPLES =~ ^[1-9][0-9]{0,3}$ ]] || stop "Samples must be a number."
  [[ $FIRE =~ ^[A-Za-z0-9_-]+$ ]] || stop "Not a folder name: $FIRE"
  [[ $MAX_PRICE =~ ^[0-9](\.[0-9]{1,2})?$ ]] || stop "max_price must be dollars an hour, such as 1.50."
  [[ $MAX_HOURS =~ ^([1-9]|[1-3][0-9]|4[0-8])$ ]] || stop "max_hours must be 1-48."
  [[ -n ${VAST_API_KEY:-} ]] || stop "The secret VAST_API_KEY is missing. See docs/CLOUD_RENDER.md."
  machines >/dev/null || stop "vast.ai did not accept the key. See its answer above."

  # Look for the files before paying for a machine.
  local path simulated spruce paths=(campfire/assets/campfire_hafemann.blend campfire/cache/firewood.blend)
  for spruce in "${SPRUCES[@]}"; do paths+=("shared/assets/spruces/$spruce.blend"); done
  for path in "${paths[@]}"; do
    exists "$ASSETS/$path" && continue
    echo "Files of the same name, and what is at the top of the bucket:"
    gcloud storage ls "gs://$BUCKET/**/${path##*/}" "gs://$BUCKET/*" 2>&1 | head -n 30 || true
    stop "Not in the bucket: $ASSETS/$path. See docs/CLOUD_RENDER.md."
  done
  simulated=$(gcloud storage ls "$ASSETS/campfire/cache/$FIRE/data/fluid_data_*.vdb" | wc -l)
  ((simulated >= 960)) || stop "The simulation $FIRE has $simulated frames in the bucket, and 960 are needed."

  # Pictures made with different settings must not end up in the same video.
  local settings="size=$SIZE samples=$SAMPLES fire=$FIRE" old
  if exists "$JOB/settings.txt"; then
    old=$(gcloud storage cat "$JOB/settings.txt")
    [[ $old == "$settings" ]] || stop "$NAME was started with other settings ($old). Choose a new name."
  else
    echo "$settings" | gcloud storage cp - "$JOB/settings.txt"
  fi
  # A key for this run only. It waits in the private bucket, because the jobs do not share files.
  ssh-keygen -q -t ed25519 -N "" -C "$LABEL" -f "$RUNNER_TEMP/key"
  gcloud storage cp "$RUNNER_TEMP/key" "$RUNNER_TEMP/key.pub" "$RUNDIR/"
  {
    echo "run=$RUN"
    echo "deadline=$(($(date +%s) + MAX_HOURS * 3600))"
  } >>"$GITHUB_OUTPUT"
}

missing() { # frames that are not in the bucket yet
  local first=${FRAMES%-*} last=${FRAMES#*-} ready i
  ready=$(gcloud storage ls "$JOB/frames/" 2>&1) || grep -q "matched no objects" <<<"$ready" || return 1
  for ((i = first; i <= last; i++)); do
    grep -q "/$(printf %04d "$i").png$" <<<"$ready" || echo "$i"
  done
}

connect() { # finds the machine: sets ID, HOST and PORT. Fails if vast.ai does not answer
  local row
  row=$(machines) || return 1
  row=$(head -n 1 <<<"$row")
  ID="" HOST="" PORT=""
  [[ -n $row ]] || return 0
  # Straight to the machine if it can be reached, otherwise through vast.ai.
  read -r ID STATUS HOST PORT < <(jq -r '(.ports["22/tcp"][0].HostPort // null) as $p
    | [.id, (.actual_status // "loading"), ((if $p then .public_ipaddr else .ssh_host end) // "-" | gsub("\\s"; "")), ($p // .ssh_port // 0)] | @tsv' <<<"$row")
}

SSH=(ssh -i "$RUNNER_TEMP/key" -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR
  -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=30 -o ServerAliveCountMax=6)
on() { "${SSH[@]}" -p "$PORT" "root@$HOST" "$@" </dev/null; }
send() { rsync -a --partial -e "${SSH[*]} -p $PORT" "$1" "root@$HOST:$2"; }

destroy() {
  echo "Removing machine $1"
  vastai destroy instance "$1" -y --raw || true
}

rent() {
  local used offers offer price machine where out area=""
  [[ $PLACE != Europe ]] || area="geolocation in [$EUROPE]"
  (($(date +%s) < DEADLINE - 900)) || stop "The time limit is over. Run again with the same name to continue."
  used=$(gcloud storage cat "$RUNDIR/machines.txt" 2>/dev/null || true)
  (($(grep -c . <<<"$used" || true) < 4)) || stop "Four machines have failed. Look at the log above."
  # Only data centres. Blender 5.3 needs driver 580 or newer.
  offers=$(vastai search offers "num_gpus=1 gpu_name=${GPU// /_} datacenter=true verified=true rentable=true cpu_arch=amd64 \
reliability>0.98 driver_version>=580.65.06 cpu_ram>=48 cpu_cores_effective>=8 disk_space>=80 inet_down>=300 inet_up>=100 \
inet_up_cost<=0.05 inet_down_cost<=0.05 direct_port_count>=1 duration>=2 dph<=$MAX_PRICE $area" --storage 80 -o dph --raw) || return 0
  while read -r offer price machine where; do
    [[ -n $offer ]] || break
    grep -qx "$machine" <<<"$used" && continue
    if out=$(vastai create instance "$offer" --image ubuntu:24.04 --disk 80 --ssh --direct --label "$LABEL" --cancel-unavail \
      --env "-e NVIDIA_DRIVER_CAPABILITIES=all" --onstart "$RUNNER_TEMP/start.sh" --raw 2>&1) && grep -q new_contract <<<"$out"; then
      echo "Rented a $GPU in $where, \$$price an hour with its disk"
      printf '%s\n' "$used" "$machine" | grep . | gcloud storage cp - "$RUNDIR/machines.txt"
      RENTED=$(date +%s)
      sleep "$((PAUSE / 2))"
      return
    fi
    tail -n 5 <<<"$out"
    grep -qiE "credit|balance|billing" <<<"$out" && stop "vast.ai refused: is there enough money in the account?"
  done < <(jq -r --argjson max "$MAX_PRICE" '.[] | select(.dph_total <= $max) | [.id, (.dph_total * 100 | round / 100), .machine_id, .geolocation] | @tsv' <<<"$offers" | head -n 5)
  echo "No free $GPU ($PLACE) for at most \$$MAX_PRICE an hour now. Trying again soon."
}

start() { # sends the scene and starts the render. Called from an if, so every step must check its result
  local frames path spruce preset=tv4k
  [[ $SIZE == 4K ]] || preset=tv
  mapfile -t frames < <(missing)
  ((${#frames[@]})) || return 0
  on "mkdir -p /render/repo/blender/{campfire/assets,campfire/cache/$FIRE/data,shared/assets/spruces}" || return 1
  send blender /render/repo/ || return 1
  send tools /render/repo/ || return 1
  # The card is tried before the large files are sent.
  if ! on "bash /render/repo/tools/cloud/machine.sh check"; then
    echo "Blender cannot use the graphics card of this machine. Taking another one."
    destroy "$ID"
    return 0
  fi
  for path in campfire/assets "campfire/cache/$FIRE/data" campfire/cache/firewood.blend "${SPRUCES[@]/#/shared/assets/spruces/}"; do
    [[ $path != shared/* ]] || path=$path.blend
    echo "Sending $path"
    mkdir -p "$RUNNER_TEMP/send"
    gcloud storage cp -r --no-user-output-enabled "$ASSETS/$path" "$RUNNER_TEMP/send/" || return 1
    send "$RUNNER_TEMP/send/" "/render/repo/blender/$(dirname "$path")/" || return 1
    find "$RUNNER_TEMP/send" -mindepth 1 -delete
    on "touch /render/visited" || return 1
  done
  on "cd /render && touch started && PRESET=$preset SAMPLES=$SAMPLES FIRE=$FIRE setsid -f bash repo/tools/cloud/machine.sh render ${frames[*]} >>log.txt 2>&1 </dev/null" || return 1
  echo "Rendering ${#frames[@]} frames"
}

fetch() { # moves finished frames to the bucket
  local names
  mkdir -p "$RUNNER_TEMP/done"
  rsync -a -e "${SSH[*]} -p $PORT" "root@$HOST:/render/done/" "$RUNNER_TEMP/done/" || return 1
  names=$(find "$RUNNER_TEMP/done" -name '*.png' -printf '%f ')
  if [[ -n $names ]]; then
    gcloud storage cp --no-user-output-enabled "$RUNNER_TEMP/done/*.png" "$JOB/frames/" || return 1
    on "cd /render/done && rm -f $names" || return 1
    find "$RUNNER_TEMP/done" -name '*.png' -delete
  fi
  rsync -a -e "${SSH[*]} -p $PORT" "root@$HOST:/render/log.txt" "$RUNNER_TEMP/log.txt" &&
    gcloud storage cp --no-user-output-enabled "$RUNNER_TEMP/log.txt" "$RUNDIR/$ID.log"
}

watch() {
  local end=$(($(date +%s) + 110 * 60)) left state failed=0 attached=""
  RENTED=$(date +%s) # a machine from an earlier turn gets the same time to answer
  gcloud storage cp --no-user-output-enabled "$RUNDIR/key" "$RUNDIR/key.pub" "$RUNNER_TEMP/"
  chmod 600 "$RUNNER_TEMP/key"
  {
    echo "#!/bin/bash"
    echo "KEY='$(cat "$RUNNER_TEMP/key.pub")' DEADLINE=$DEADLINE"
    cat tools/cloud/machine-start.sh
  } >"$RUNNER_TEMP/start.sh"
  while (($(date +%s) < end)); do
    # If somebody does not answer, do nothing: a second machine must not be rented by mistake.
    if ! left=$(missing) || ! connect; then
      echo "No answer from Google Cloud or vast.ai. Trying again."
      sleep "$PAUSE"
      continue
    fi
    if [[ -z $left ]]; then
      echo "Everything is rendered."
      [[ -z $ID ]] || destroy "$ID"
      return
    fi
    (($(date +%s) < DEADLINE)) || stop "The time limit is over. Run again with the same name to continue."
    if [[ -z $ID ]]; then
      rent
    elif state=$(on "touch /render/visited; cd /render && ls ready started exit 2>/dev/null; cat exit 2>/dev/null; true"); then
      RENTED=$(date +%s)
      if grep -qx started <<<"$state"; then
        if ! fetch; then
          echo "The copy from the machine failed. Trying again."
        elif grep -qx exit <<<"$state" && [[ -n $(missing) ]]; then
          # The program has ended, everything it made is fetched, and frames are still missing.
          grep -v "^Saved" "$RUNNER_TEMP/log.txt" | tail -n 60
          stop "The render failed on the machine. The end of its log is above."
        fi
      elif grep -qx ready <<<"$state"; then
        if start; then failed=0; else
          failed=$((failed + 1))
          ((failed < 3)) || { destroy "$ID"; failed=0; }
        fi
      fi
    elif [[ $STATUS == exited || $STATUS == offline ]] || (($(date +%s) - RENTED > 1200)); then
      echo "The machine does not answer (state $STATUS). The end of its own log:"
      timeout 60 vastai logs "$ID" --tail 40 || true
      echo "Taking another one."
      destroy "$ID"
      RENTED=$(date +%s)
    elif [[ $STATUS == running && $attached != "$ID" ]]; then
      # The start script adds the key too, but vast.ai may write its own list of keys over it.
      if vastai attach ssh "$ID" "$(cat "$RUNNER_TEMP/key.pub")" --raw; then attached=$ID; fi
    else
      echo "Waiting for the machine (state $STATUS). It may refuse the key for the first minutes."
    fi
    echo "$(date +%H:%M) $(grep -c . <<<"$left" || true) frames left"
    sleep "$PAUSE"
  done
}

remove() {
  local try list id
  for try in 1 2 3 4 5; do
    if list=$(machines); then
      [[ -n $list ]] || { echo "No machines left."; return; }
      for id in $(jq -r .id <<<"$list"); do destroy "$id"; done
    fi
    sleep "$((try * PAUSE / 10))"
  done
  stop "Could not make sure that the machine is gone. Check https://cloud.vast.ai/instances/ and destroy it there."
}

result() {
  local first=${FRAMES%-*} last=${FRAMES#*-} video i left kind=4k
  [[ $SIZE == 4K ]] || kind=full_hd
  video="result/campfire_$kind.mp4"
  mkdir -p result part
  gcloud storage rm "$RUNDIR/key" "$RUNDIR/key.pub" || true
  gcloud storage cp "$RUNDIR/*.log" result/ || true
  gcloud storage cp "$JOB/frames/$(printf %04d "$first").png" result/first.png || true
  if grep -h "MISSING IMAGE" result/*.log 2>/dev/null | sort -u; then
    echo "::warning::Some textures were not found. Look at first.png carefully."
  fi
  grep -hE "^Frame [0-9]+: " result/*.log 2>/dev/null |
    awk '{ s += $3; n++ } END { if (n) printf "%d frames in this run, %.0f s each on average (on RTX 5090 and RTX PRO 6000 S two are rendered at once)\n", n, s / n }' |
    tee -a "$GITHUB_STEP_SUMMARY" || true
  left=$(missing) || stop "Google Cloud did not answer."
  [[ -z $left ]] || stop "$(grep -c . <<<"$left") frames are missing, so there is no video. Run again with the same name to continue."

  # All frames in 4K may not fit on the disk, so they go to ffmpeg in small groups.
  # Close to lossless: the video of the app is made from this.
  for ((i = first; i <= last; i += 40)); do
    local names=() k
    for ((k = i; k < i + 40 && k <= last; k++)); do names+=("$JOB/frames/$(printf %04d "$k").png"); done
    gcloud storage cp --no-user-output-enabled "${names[@]}" part/ </dev/null
    cat part/*.png
    rm part/*.png
  done | ffmpeg -y -hide_banner -nostats -loglevel warning -f image2pipe -c:v png -framerate 30 -i - \
    -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709" \
    -an -c:v libx264 -profile:v high -preset medium -crf 12 -g 60 -movflags +faststart "$video"
  i=$(ffprobe -v error -select_streams v -show_entries stream=nb_frames -of csv=p=0 "$video")
  ((i == last - first + 1)) || stop "The video has $i frames, not $((last - first + 1))."
  gcloud storage cp "$video" "$JOB/"
  ls -lh result
}

"$1"
