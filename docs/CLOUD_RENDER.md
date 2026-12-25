# Rendering the campfire on Google Cloud

The workflow `Render campfire in the cloud` starts a GPU machine, renders in 4K or Full HD, gives the video as an
artifact and deletes the machine. Only the campfire needs this: other scenes are rendered once as stills.

- Finished frames go to a private bucket at once. A stopped render continues with a new run and **the same name**.
- Change the scene, and you need **a new name**, or old and new pictures end up in the same video.
- Google itself deletes every machine after `max_hours`, even if GitHub fails. The bucket is not deleted.
- The repository is public, so anyone signed in to GitHub can download the artifact. It has the video, the first
  picture and the logs. The models stay in the bucket: many are "render only", so **never make the bucket public**.

## Set up once

1. In Google Cloud, use a paid billing account (a Free Trial account cannot use GPUs) and set a budget alert.
2. **IAM & Admin > Quotas**: 1 GPU of the wanted kind in the wanted region, and 1 in "GPUs (all regions)". Spot machines may need
   the "Preemptible" quota of the same GPU. More machines at once need more.
3. Open Cloud Shell and run this. Change the first two lines:

```bash
PROJECT=my-project-id
BUCKET=my-private-bucket-name
REGION=europe-west4
REPO=olljanat-ai/lapin-tunnelma

gcloud config set project $PROJECT
gcloud services enable compute.googleapis.com storage.googleapis.com iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com
gcloud storage buckets create gs://$BUCKET --location=$REGION --uniform-bucket-level-access --public-access-prevention

# github-render starts and deletes machines. render-vm is used by the machine and reaches only the bucket.
gcloud iam service-accounts create github-render
gcloud iam service-accounts create render-vm
GITHUB=serviceAccount:github-render@$PROJECT.iam.gserviceaccount.com
VM=render-vm@$PROJECT.iam.gserviceaccount.com
for who in $GITHUB serviceAccount:$VM; do
  for role in roles/storage.objectAdmin roles/storage.legacyBucketReader; do
    gcloud storage buckets add-iam-policy-binding gs://$BUCKET --member=$who --role=$role
  done
done
gcloud projects add-iam-policy-binding $PROJECT --member=$GITHUB --role=roles/compute.instanceAdmin.v1 --condition=None
gcloud iam service-accounts add-iam-policy-binding $VM --member=$GITHUB --role=roles/iam.serviceAccountUser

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

4. Add the three printed lines in GitHub: **Settings > Secrets and variables > Actions > Variables**. None of them is a password.
5. The workflow file must be in `main`. GitHub does not show it before that.

### If the bucket is made again

A new bucket has no permissions, even with the old name. Give them again in Cloud Shell. This does no harm if they are already there:

```bash
PROJECT=my-project-id
BUCKET=my-private-bucket-name
for who in github-render render-vm; do
  for role in roles/storage.objectAdmin roles/storage.legacyBucketReader; do
    gcloud storage buckets add-iam-policy-binding gs://$BUCKET \
      --member=serviceAccount:$who@$PROJECT.iam.gserviceaccount.com --role=$role
  done
done
```

## Which GPU

| Choice | Regions | Notes |
|---|---|---|
| V100 | `europe-west4`, not `europe-north1` | 16 GB, no ray tracing cores. Expect the speed of the RTX 4050 or less: use Full HD |
| L4 | `europe-west4`, not `europe-north1` | 24 GB |
| RTX PRO 6000 | both | 96 GB, by far the fastest |

A quota in a region does not mean that Google has the GPU there. Not included: K80 is too old for Blender 5 and no longer rented,
P100 is no longer in Google's list, and P4 is far slower than V100 with only 8 GB. V100 needs the 580 driver, which `vm.sh`
installs: newer ones do not support it. The bucket can stay in another region: copying the files costs some cents.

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
   On the RTX PRO 6000 two are rendered at once, so it takes half of that.
2. **Full loop:** the same name, frames `1-900`, and `max_hours` a few hours more than the estimate. Finished test frames are used.

24 samples are the same as in the 720p preview. Four 4K pixels become one in Full HD, so the smaller video is cleaner than
its number of samples suggests. To stop, cancel the run: the machines are still deleted. Wait for the job `finish`.
If something fails, start a new run with the same name. Do not use "Re-run failed jobs": its time limit is the old one.

## Full HD for the app

A Full HD render is called `campfire_tv.mp4`; use the same command for it.

```
ffmpeg -i campfire_tv4k.mp4 -vf "scale=1920:1080:flags=lanczos,format=yuv420p" -an -c:v libx264 -profile:v high -level 4.1 -preset fast -crf 19 -maxrate 5M -bufsize 10M -g 60 -color_primaries bt709 -color_trc bt709 -colorspace bt709 -movflags +faststart fire_far.mp4
```

Then `docs/MEDIA.md`. The film grain gets softer when the picture is made smaller, so compare on the TV.

## When everything is ready

Check in the Google Cloud console that no machines or disks are left. Before the credits end, delete the bucket too, with all
its frames and models, when the video is safe elsewhere: `gcloud storage rm -r gs://my-private-bucket-name`
