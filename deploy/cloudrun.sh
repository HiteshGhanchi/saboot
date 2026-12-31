#!/usr/bin/env bash
# Puts Saboot on Google Cloud Run. Made for Google Cloud Shell, where gcloud is ready and signed in:
#   git clone https://github.com/HiteshGhanchi/saboot && cd saboot && bash deploy/cloudrun.sh
# Needs a project with billing on. Asks for each key once and keeps it in Secret Manager. Run it again to update.
set -euo pipefail
REGION=${REGION:-asia-south1}
PROJECT=$(gcloud config get-value project 2>/dev/null || true)
if [ -z "$PROJECT" ] || [ "$PROJECT" = "(unset)" ]; then echo "Pick a project first: gcloud config set project YOUR_PROJECT_ID"; exit 1; fi
echo "Project: $PROJECT, region: $REGION"

gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com

ACCOUNT="$(gcloud projects describe "$PROJECT" --format='value(projectNumber)')-compute@developer.gserviceaccount.com"
gcloud projects add-iam-policy-binding "$PROJECT" --member "serviceAccount:$ACCOUNT" --role roles/run.builder --condition None --quiet >/dev/null

SECRETS=""
for NAME in DEEPGRAM_API_KEY ASSEMBLYAI_API_KEY GROQ_API_KEY NVIDIA_API_KEY FI_API_KEY FI_SECRET_KEY; do
  if ! gcloud secrets describe "$NAME" >/dev/null 2>&1; then
    read -rsp "$NAME (nothing shows while you paste; Enter alone skips it): " VALUE; echo
    VALUE=$(printf %s "$VALUE" | tr -d '[:space:]')
    [ -z "$VALUE" ] && continue
    printf %s "$VALUE" | gcloud secrets create "$NAME" --data-file=- --quiet
    unset VALUE
  fi
  gcloud secrets add-iam-policy-binding "$NAME" --member "serviceAccount:$ACCOUNT" --role roles/secretmanager.secretAccessor --quiet >/dev/null
  SECRETS="$SECRETS${SECRETS:+,}$NAME=$NAME:latest"
done

# One instance: each visitor's demo shop lives in its memory. CPU stays on so the voice loads and traces are sent between requests.
gcloud run deploy saboot --source . --region "$REGION" --allow-unauthenticated \
  --cpu 2 --memory 2Gi --cpu-boost --no-cpu-throttling --min-instances 0 --max-instances 1 \
  --concurrency 40 --timeout 3600 --set-secrets "$SECRETS" --quiet

echo; echo "Live link: $(gcloud run services describe saboot --region "$REGION" --format='value(status.url)')"
