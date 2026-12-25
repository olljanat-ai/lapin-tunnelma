#!/bin/bash
# Used by .github/workflows/render-campfire.yml: prepare, watch, remove or result.
set -euo pipefail
JOB="gs://$BUCKET/renders/$NAME"
RUNDIR="$JOB/runs/$RUN"
export CLOUDSDK_CORE_PROJECT=$PROJECT CLOUDSDK_CORE_DISABLE_PROMPTS=1

stop() { echo "::error::$1"; exit 1; }
exists() { # stops if Google answers anything else than yes or no, such as a missing permission
  local out
  out=$(gcloud storage ls "$1" 2>&1) && return
  grep -q "matched no objects" <<<"$out" && return 1
  echo "$out"
  stop "Google did not let the workflow look for $1: see its answer above. If the bucket was made again, its permissions must be given again too: docs/CLOUD_RENDER.md."
}
machines() { gcloud compute instances list --filter="labels.render=$NAME" --format="csv[no-heading](name,zone.basename(),status)"; }

prepare() {
  [[ $NAME =~ ^[a-z][a-z0-9-]{0,40}$ ]] || stop "The name may have small letters, digits and hyphens only."
  [[ $FRAMES =~ ^([1-9][0-9]*)-([1-9][0-9]*)$ ]] || stop "Give the frames as 1-900."
  local first=${BASH_REMATCH[1]} last=${BASH_REMATCH[2]}
  ((first <= last && last <= 900)) || stop "The frames must be between 1 and 900."
  [[ $SAMPLES =~ ^[1-9][0-9]{0,3}$ ]] || stop "Samples must be a number."
  [[ $FIRE =~ ^[A-Za-z0-9_-]+$ ]] || stop "Not a folder name: $FIRE"
  [[ $MAX_HOURS =~ ^([1-9]|[1-3][0-9]|4[0-8])$ ]] || stop "max_hours must be 1-48."

  [[ $REGION != europe-north1 || $GPU == "RTX PRO 6000" ]] || stop "Google has no $GPU in $REGION. Choose europe-west4."

  # Without its files Blender would wait or fail on an expensive machine, so look for them first.
  local assets="gs://$BUCKET/assets/blender" path simulated
  for path in campfire/assets/campfire_hafemann.blend campfire/cache/firewood.blend shared/assets/spruces/N6.blend; do
    exists "$assets/$path" && continue
    echo "Files of the same name, and what is at the top of the bucket:"
    gcloud storage ls "gs://$BUCKET/**/${path##*/}" "gs://$BUCKET/*" 2>&1 | head -n 30 || true
    stop "Not in the bucket: $assets/$path. See docs/CLOUD_RENDER.md."
  done
  simulated=$(gcloud storage ls "$assets/campfire/cache/$FIRE/data/fluid_data_*.vdb" | wc -l)
  ((simulated >= 960)) || stop "The simulation $FIRE has $simulated frames in the bucket, and 960 are needed."

  # Pictures made with different settings must not end up in the same video.
  local settings="size=$SIZE samples=$SAMPLES fire=$FIRE" old
  if exists "$JOB/settings.txt"; then
    old=$(gcloud storage cat "$JOB/settings.txt")
    [[ $old == "$settings" ]] || stop "$NAME was started with other settings ($old). Choose a new name."
  else
    echo "$settings" | gcloud storage cp - "$JOB/settings.txt"
  fi
  git archive --format=tar.gz HEAD blender tools | gcloud storage cp - "$RUNDIR/code.tar.gz"
  {
    echo "run=$RUN"
    echo "deadline=$(($(date +%s) + MAX_HOURS * 3600))"
  } >>"$GITHUB_OUTPUT"
}

create() { # number of the machine
  local n=$1 zone out left preset=tv4k options
  case $GPU in
    V100) options=(--machine-type=n1-highmem-8 "--accelerator=type=nvidia-tesla-v100,count=1" --boot-disk-type=pd-balanced) ;;
    L4) options=(--machine-type=g2-standard-16 --boot-disk-type=pd-balanced) ;;
    "RTX PRO 6000") options=(--machine-type=g4-standard-48 --boot-disk-type=hyperdisk-balanced) ;;
    *) stop "Unknown GPU: $GPU" ;;
  esac
  [[ $SIZE == 4K ]] || preset=tv
  left=$((DEADLINE - $(date +%s)))
  ((left > 600)) || stop "The time limit is over. Run again with the same name to continue."
  if [[ $SPOT == true ]]; then options+=(--provisioning-model=SPOT); else options+=(--provisioning-model=STANDARD); fi
  for zone in "$REGION"-{a,b,c,d}; do
    if out=$(gcloud compute instances create "render-$NAME-$n" --zone="$zone" \
      "${options[@]}" --instance-termination-action=DELETE --max-run-duration="${left}s" \
      --maintenance-policy=TERMINATE --no-restart-on-failure \
      --image-family=ubuntu-2404-lts-amd64 --image-project=ubuntu-os-cloud \
      --boot-disk-size=100GB \
      --service-account="render-vm@$PROJECT.iam.gserviceaccount.com" --scopes=cloud-platform \
      --labels="render=$NAME" --metadata-from-file=startup-script=tools/cloud/vm.sh \
      --metadata="job=$JOB,run=$RUN,number=$n,machines=$VMS,frames=$FRAMES,samples=$SAMPLES,fire=$FIRE,preset=$preset" 2>&1); then
      echo "Machine $n started in $zone"
      return
    fi
    echo "$zone: $(grep -v '^$' <<<"$out" | tail -n 3)"
    grep -qiE "quota" <<<"$out" && stop "Not enough GPU quota in $REGION. See docs/CLOUD_RENDER.md."
    # Not just "permission": Google says that about zones that do not exist, too.
    grep -qE "Required '[^']+' permission" <<<"$out" && stop "Google refused to create the machine: see above."
  done
  echo "No free $GPU in $REGION now. Trying again soon."
}

watch() {
  local end=$(($(date +%s) + 110 * 60)) states list n line zone status ready
  while (($(date +%s) < end)); do
    # If Google does not answer, do nothing: a second machine must not be started by mistake.
    # The machines are listed first: one that has turned itself off has already written its state.
    if ! list=$(machines) || ! states=$(gcloud storage ls "$RUNDIR/**"); then
      echo "No answer from Google Cloud. Trying again."
      sleep 60
      continue
    fi
    ready=0
    for ((n = 1; n <= VMS; n++)); do
      if grep -q "/$n.failed$" <<<"$states"; then
        gcloud storage cat "$RUNDIR/$n.log" | tail -n 60 || true
        stop "The render failed on machine $n. The end of its log is above."
      elif grep -q "/$n.done$" <<<"$states"; then
        ready=$((ready + 1))
      elif line=$(grep "^render-$NAME-$n," <<<"$list"); then
        IFS=, read -r _ zone status <<<"$line"
        if [[ $status == TERMINATED ]]; then
          stop "Machine $n turned itself off without a report. Can render-vm@$PROJECT.iam.gserviceaccount.com use the bucket? See docs/CLOUD_RENDER.md."
        fi
      else
        create "$n"
      fi
    done
    if ((ready == VMS)); then
      echo "Everything is rendered."
      return
    fi
    echo "$(date +%H:%M) $(gcloud storage ls "$JOB/frames/" 2>/dev/null | grep -c png || true) frames ready"
    (($(date +%s) < DEADLINE)) || stop "The time limit is over. Run again with the same name to continue."
    sleep 60
  done
}

remove() {
  local list name zone
  list=$(machines) || stop "Could not list the machines. Check the Google Cloud console."
  while IFS=, read -r name zone _; do
    [[ -z $name ]] || gcloud compute instances delete "$name" --zone="$zone" </dev/null || true
  done <<<"$list"
  list=$(machines) || stop "Could not list the machines. Check the Google Cloud console."
  [[ -z $list ]] || stop "A machine is still there. Delete it by hand in the Google Cloud console."
  echo "No machines left."
}

result() {
  mkdir -p result
  gcloud storage cp "$RUNDIR/*.log" "$RUNDIR/*.mp4" "$RUNDIR/first.png" result/ || true
  if grep -h "MISSING IMAGE" result/*.log 2>/dev/null | sort -u; then
    echo "::warning::Some textures were not found. Look at first.png carefully."
  fi
  grep -hE "^Frame [0-9]+: " result/*.log 2>/dev/null |
    awk '{ s += $3; n++ } END { if (n) printf "%d frames in this run, %.0f s each on average (two are rendered at once on RTX PRO 6000)\n", n, s / n }' |
    tee -a "$GITHUB_STEP_SUMMARY"
  ls result/*.mp4
}

"$1"
