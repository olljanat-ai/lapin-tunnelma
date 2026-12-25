# Releasing to Google Play

The workflow **Release to Google Play** builds the release bundle, signs it with the upload key and, if a track is given,
uploads it to Google Play. It runs only when started by hand, and only from `main`. The normal build is not signed.

## Set up signing, once

1. Create the upload key on your own computer, outside the repository folder. In PowerShell:

```powershell
& "$env:ProgramFiles\Android\Android Studio\jbr\bin\keytool.exe" -genkeypair -keystore "$HOME\lapin-upload.p12" -storetype PKCS12 -alias upload -keyalg RSA -keysize 4096 -validity 10000 -dname "CN=Lapin Tunnelma"
```

   It asks for a new password. The alias must be `upload`. Keep the file and the password in a safe place, with a backup.
   Google keeps the key that signs the app for users (Play App Signing), so a lost upload key can be replaced in Play Console.

2. In GitHub: **Settings > Environments > New environment**, name `google-play`. Under **Deployment branches and tags**
   choose **Selected branches and tags** and add `main`.
3. In that environment, **Add environment secret** twice:
   - `UPLOAD_KEYSTORE_PASSWORD`: the password.
   - `UPLOAD_KEYSTORE_BASE64`: the key as text. This copies it to the clipboard:

```powershell
[Convert]::ToBase64String([IO.File]::ReadAllBytes("$HOME\lapin-upload.p12")) | Set-Clipboard
```

## First release: upload by hand

Google's upload interface works only after the app has its first upload.

1. **Actions > Release to Google Play > Run workflow**, with an empty track.
2. Download the artifact `lapin-tunnelma-release` and unzip it.
3. Upload `lapin-tunnelma.aab` in Play Console to the internal test of Android TV.

## Set up uploading, once

GitHub signs in to Google without a stored key, in the same way as in `docs/CLOUD_RENDER.md`. The Google Cloud project, the pool
`github` and the variables `GCP_PROJECT` and `GCP_WIF_PROVIDER` must exist already: they are made there.

1. In Cloud Shell. Change the first line:

```bash
PROJECT=my-project-id
REPO=olljanat-ai/lapin-tunnelma

gcloud config set project $PROJECT
gcloud services enable androidpublisher.googleapis.com
gcloud iam service-accounts create play-upload
NUMBER=$(gcloud projects describe $PROJECT --format='value(projectNumber)')
gcloud iam service-accounts add-iam-policy-binding play-upload@$PROJECT.iam.gserviceaccount.com \
  --role=roles/iam.workloadIdentityUser \
  --member=principalSet://iam.googleapis.com/projects/$NUMBER/locations/global/workloadIdentityPools/github/attribute.repository/$REPO
echo "play-upload@$PROJECT.iam.gserviceaccount.com"
```

2. In Play Console: **Users and permissions > Invite new users**, with the printed address. Give it access only to this app, with the
   permission to release to testing tracks. Add the permission to release to production only when it is needed.

## Every release

1. Raise `versionCode` in `app/build.gradle`, and `versionName` if you like. Merge to `main`. Google Play refuses a number it has seen.
2. **Actions > Release to Google Play > Run workflow**. Choose the track:

| Track | Meaning |
|---|---|
| (empty) | Only build and sign |
| `tv:qa` | Internal test |
| `tv:` and the name of the test | Closed test |
| `tv:beta` | Open test |
| `tv:production` | Production |

   These are the names of Android TV's own tracks. If the app uses the common tracks in Play Console, leave out `tv:`.

3. Without **Release to the track at once** the release is a draft: open it in Play Console, add the release notes and roll it
   out. Until the app has been published for the first time, Google may accept only drafts.

The repository is public, so anyone signed in to GitHub can download the signed bundle. It has nothing secret: the key is not in it.
