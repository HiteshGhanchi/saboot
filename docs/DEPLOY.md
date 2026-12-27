# Putting Saboot online

**Choice: one Docker container on Google Cloud Run in Mumbai (`asia-south1`).** It is close to the customers, handles the live call connection for up to 60 minutes, sleeps when nobody calls, and gives an https address, which browsers require before they allow a microphone.

The hackathon does not ask for a hosted link. It asks for a public repo, setup steps and a video. A link lets judges try it.

## Two ways to run it

| | Laptop, or a server with a graphics card | Cloud container |
|---|---|---|
| Listening | Maya, open model on our card | Deepgram nova-3 |
| Meaning kept on 116 test clips | 108 | **113** |
| Checking a one-word "haan" | Deepgram, a different company's model | Deepgram's mixed-language mode, less independent |
| Speaking, turn-taking | open models on the processor | the same |
| Data | one demo shop | a private demo shop per visitor, in memory |
| Good for | the video, and "the voice runs on open models" | a link anyone can open |

Same code. `SABOOT_LISTENER=deepgram` is the switch.

## Before you share a link

1. **Add a small paid balance on Groq.** The free plan allows 100 requests a day per model, about 12 calls. After that every caller is passed to a person. This happened in our own testing. Do not put `NVIDIA_API_KEY` on a server for real customers: NVIDIA's free service is for testing only, without personal data.
2. **Check the Deepgram credit.** Listening costs money too.
3. **Limits are built in:** 40 turns per visitor and 300 turns a day (`SABOOT_DAILY_TURNS`). Someone who clears cookies gets a new 40, but not past the daily total.

## Try the container on your own computer

```powershell
docker build -t saboot .
```

```powershell
docker run --rm -p 8080:8080 --env-file .env saboot
```

Open http://localhost:8080. Copy `.env.example` to `.env` and fill it in first.

## Put it on Cloud Run

You need a Google Cloud project with billing on, and the `gcloud` program. Run these from the project folder.

**1. Store the keys.** Do this once for each of `GROQ_API_KEY`, `DEEPGRAM_API_KEY`, `FI_API_KEY` and `FI_SECRET_KEY`. Notepad opens; paste the key, save and close.

```powershell
notepad key.txt
```

```powershell
gcloud secrets create GROQ_API_KEY --data-file=key.txt
```

```powershell
Remove-Item key.txt
```

Save the file without an empty line at the end, or the key will not work. Then let the service read the secrets: in the Google Cloud console, give the service account Cloud Run uses the role *Secret Manager Secret Accessor*.

**2. Deploy.**

```powershell
gcloud run deploy saboot --source . --region asia-south1 --allow-unauthenticated --cpu 2 --memory 2Gi --cpu-boost --min-instances 0 --max-instances 1 --concurrency 40 --timeout 3600 --set-secrets "GROQ_API_KEY=GROQ_API_KEY:latest,DEEPGRAM_API_KEY=DEEPGRAM_API_KEY:latest,FI_API_KEY=FI_API_KEY:latest,FI_SECRET_KEY=FI_SECRET_KEY:latest"
```

**Tested on a laptop, not on Cloud Run yet:** the image is 914 MB, starts in about 8 seconds and used about 360 MB of memory when limited to 2 processors and 2 GB. Two spoken calls worked from end to end, with the first sound 1.9 to 3.5 seconds after the customer stopped. The daily model limit was used up, so those calls were handed to a person.

**Why these settings**

- `--max-instances 1`: visitors' demo shops live in one server's memory. Two servers would not see each other's calls. This is the main limit of this version.
- `SABOOT_THREADS=1` (already in the image): with six threads on two processors, the voice took 4.8 seconds for a line that now takes 0.5.
- `--timeout 3600`: the default ends calls after 5 minutes.
- `--min-instances 0`: costs nothing while idle, but the first visitor waits for it to start. Set it to 1 on judging day.

**3. Check it.** Open the link, start a call and say "मेरा केटल टूटा है". Then find the trace in Future AGI.

**To take it down:** `gcloud run services delete saboot --region asia-south1`

## A real shop, later

Not built. In this order, because each step removes a limit of the one before:

1. **Postgres** for the case records, and photos in file storage. Now more than one server can run.
2. **Login and real orders:** the shop's own sign-in, order system, courier and payment gateway in place of the simulators.
3. **A scheduled job** for promises. It must run even when nobody is calling.
4. **Our own listening server:** Maya on a graphics card, once calls are frequent enough that a card costs less than Deepgram.
5. **Phone calls that know the caller.** The phone line itself is built ([PHONE.md](PHONE.md)), but every caller is the demo customer.

| If this breaks | The caller gets |
|---|---|
| First language model | the second model |
| Both models | a person, with the case written up |
| Maya | Deepgram |
| Payment gateway does not answer | "I will check first, I will not send it twice" |
| Future AGI | nothing changes |
