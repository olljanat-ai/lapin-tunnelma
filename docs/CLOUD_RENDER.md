# Rendering the campfire on vast.ai

The workflow `Render campfire in the cloud` rents a machine with a fast graphics card from [vast.ai](https://vast.ai), renders in
4K or Full HD, gives the video as an artifact and removes the machine. Only the campfire needs this: other scenes are
rendered once as stills. Google Cloud keeps the files, but gave no quota for its own graphics cards (December 2026).

- Finished frames go to the private bucket every minute. A stopped render continues with a new run and **the same name**.
- Change the scene, and you need **a new name**, or old and new pictures end up in the same video.
- Only machines in data centres are rented, in Europe unless you choose otherwise. Still, its owner could look at the files.
- The machine gets no keys to Google Cloud or GitHub. The workflow copies the source files to it and the frames from it.
- The machine removes itself after `max_hours`, or if GitHub has not visited it for an hour.
- The repository is public, so anyone signed in to GitHub can download the artifact. It has the video, the first
  picture and the logs. The models stay in the bucket: many are "render only", so **never make the bucket public**.

## Set up vast.ai once

1. Make an account at vast.ai and add about $15. Leave automatic top-up (autobilling) **off**: then the balance is the most you can lose.
2. Make an API key in the vast.ai console under **Keys**.
3. In GitHub: **Settings > Secrets and variables > Actions > Secrets > New repository secret**, name `VAST_API_KEY`.
   Never put the key in a file, a variable or a chat.

## Set up the bucket once

Run in Google Cloud Shell. Change the first two lines. It does no harm to run it again, and it must be run again if the
bucket is made again: a new bucket has no permissions, even with the old name. "Already exists" errors are fine.

```bash
PROJECT=my-project-id
BUCKET=my-private-bucket-name
REGION=europe-west4
REPO=olljanat-ai/lapin-tunnelma

gcloud config set project $PROJECT
gcloud services enable storage.googleapis.com iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com
gcloud storage buckets create gs://$BUCKET --location=$REGION --uniform-bucket-level-access --public-access-prevention
gcloud iam service-accounts create github-render
for role in roles/storage.objectAdmin roles/storage.legacyBucketReader; do
  gcloud storage buckets add-iam-policy-binding gs://$BUCKET \
    --member=serviceAccount:github-render@$PROJECT.iam.gserviceaccount.com --role=$role
done

# GitHub signs in without a stored key, and only from the main branch of this repository.
gcloud iam workload-identity-pools create github --location=global
gcloud iam workload-identity-pools providers create-oidc lapin --location=global --workload-identity-pool=github \
  --issuer-uri=https://token.actions.githubusercontent.com \
  --attribute-mapping=google.subject=assertion.sub,attribute.repository=assertion.repository \
  --attribute-condition="assertion.repository == '$REPO' && assertion.ref == 'refs/heads/main'"
NUMBER=$(gcloud projects describe $PROJECT --format='value(projectNumber)')
gcloud iam service-accounts add-iam-policy-binding github-render@$PROJECT.iam.gserviceaccount.com \
  --role=roles/iam.workloadIdentityUser \
  --member=principalSet://iam.googleapis.com/projects/$NUMBER/locations/global/workloadIdentityPools/github/attribute.repository/$REPO

echo "GCP_PROJECT      $PROJECT"
echo "GCP_BUCKET       $BUCKET"
echo "GCP_WIF_PROVIDER projects/$NUMBER/locations/global/workloadIdentityPools/github/providers/lapin"
```

Add the three printed lines in GitHub: **Settings > Secrets and variables > Actions > Variables**. None of them is a password.

## Send the files from the PC

With the Google Cloud CLI, after `gcloud auth login`, in the folder of the repository. Run again when a file changes.

```powershell
$to = 'gs://my-private-bucket-name/assets/blender'
gcloud storage rsync -r blender/campfire/assets "$to/campfire/assets"
gcloud storage rsync -r blender/shared/assets/spruces "$to/shared/assets/spruces"
gcloud storage cp blender/campfire/cache/firewood.blend "$to/campfire/cache/"
gcloud storage rsync -r blender/campfire/cache/flames_slow/data "$to/campfire/cache/flames_slow/data"
```

`flames_slow` must be complete (960 frames) first. It is the slower fire: the user found `flames_30s` too fast on the TV.

## Render

**Actions > Render campfire in the cloud > Run workflow.**

1. **Test:** frames `1-5`, `max_hours` 2. Look at `first.png` beside the accepted picture, and at the warnings of the run.
   The summary shows the seconds for each frame: hours for the loop = seconds x 900 / 3600.
   On the RTX 5090 and RTX PRO 6000 S two are rendered at once, so it takes half of that.
2. **Full loop:** the same name, frames `1-900`, and `max_hours` a few hours more than the estimate. Finished test frames are used.

24 samples are the same as in the 720p preview. Four 4K pixels become one in Full HD, so the smaller video is cleaner than
its number of samples suggests. If no machine is free, the workflow keeps looking until `max_hours`: choose another card,
a higher `max_price` or `Anywhere`. To stop, cancel the run and wait for the job `finish`, which removes the machine.
If something fails, start a new run with the same name. Do not use "Re-run failed jobs": its time limit is the old one.

## Full HD for the app

A Full HD render is called `campfire_full_hd.mp4`; use the same command for it.

```
ffmpeg -i campfire_4k.mp4 -vf "scale=1920:1080:flags=lanczos,format=yuv420p" -an -c:v libx264 -profile:v high -level 4.1 -preset fast -crf 19 -maxrate 5M -bufsize 10M -g 60 -color_primaries bt709 -color_trc bt709 -colorspace bt709 -movflags +faststart fire_far.mp4
```

Then `docs/MEDIA.md`. The film grain gets softer when the picture is made smaller, so compare on the TV.

## When everything is ready

Check that https://cloud.vast.ai/instances/ is empty. Before the Google credits end, delete the bucket too, with all its frames
and models, when the video is safe elsewhere: `gcloud storage rm -r gs://my-private-bucket-name`
