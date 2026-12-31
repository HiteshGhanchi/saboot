# Putting Saboot online

**Choice: one Docker container on one small AWS server in Mumbai (EC2, `ap-south-1`).** It is close to the customers, always awake, and has an https address, which browsers require for the microphone. The same container also runs on Google Cloud Run, which sleeps when nobody calls.

The hackathon does not ask for a hosted link. It asks for a public repo, setup steps and a video. A link lets judges try it.

## Two ways to run it

| | Laptop, or a server with a graphics card | Cloud container |
|---|---|---|
| Listening | Maya, open model on our card | Deepgram nova-3 |
| Meaning kept on 116 test clips | 108 | **113** |
| Checking a one-word "haan" | Deepgram, a different company's model | Deepgram's mixed-language mode, less independent |
| Speaking | AssemblyAI's Shubham voice. The open Indic Tiny TTS on the processor takes over when it does not answer within 4 seconds | the same |
| Turn-taking | open model on the processor | the same |
| Data | one demo shop | a private demo shop per visitor, in memory |
| Good for | the video, and listening on an open model | a link anyone can open |

Same code. `SABOOT_LISTENER=deepgram` is the switch. `SABOOT_SPEAKER=tiny` keeps the voice on your own processor too: with the hosted voice, Saboot's own sentences, with the item, dates and amounts, go to AssemblyAI.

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

## Put it on AWS

About $0.72 a day before tax, day and night: a `t3.small` server (2 processors, 2 GB), its disk and its address, at AWS's Mumbai prices in December 2026.

Sign in to AWS, pick the Mumbai region, open [CloudShell](https://ap-south-1.console.aws.amazon.com/cloudshell/home?region=ap-south-1), AWS's terminal in the browser, and run:

```bash
git clone https://github.com/HiteshGhanchi/saboot && cd saboot && bash deploy/ec2.sh
```

A new AWS account may not have CloudShell yet. Then install the [AWS CLI](https://aws.amazon.com/cli/) on your computer, run `aws login`, and run the same script in Git Bash, Linux or macOS.

[The script](../deploy/ec2.sh) takes each key from your environment, or asks for it once, and keeps it encrypted in Parameter Store. Then it starts the server, builds the container on it and prints the live link. Run it again to update.

`NVIDIA_API_KEY` is only for a hackathon demo with the made-up shop. Press Enter to skip it for anything else.

- **https without buying a domain:** the link uses [sslip.io](https://sslip.io), a free service whose names point at the address written in them. [Caddy](https://caddyserver.com) gets the certificate and passes calls to Saboot.
- **Open to the internet:** only ports 80 and 443. There is no SSH. For a terminal, use Connect, then Session Manager, on the server's page.
- **The server's permissions:** it can read its own keys, and the container cannot use the server's AWS identity.

**To take it down, and stop paying:** `bash deploy/ec2.sh delete`

**Tested on a laptop on 27 December 2026** with 2 processors and 1.5 GB, behind Caddy with https: a two-turn spoken call gave the right answers and used about 420 MB of memory. 

**Deployed the same day** at https://saboot.3-111-115-131.sslip.io, in about 4 minutes. Three spoken calls over the internet gave the right answers, two of them at the same time, with the first sound 2.8 to 4.3 seconds after the customer stopped. The customer was a computer voice.

## Or on Google Cloud Run

You need a Google Cloud project with billing on. Nothing to install: open [Cloud Shell](https://shell.cloud.google.com), Google's terminal in the browser, and run:

```bash
gcloud config set project YOUR_PROJECT_ID
```

```bash
git clone https://github.com/HiteshGhanchi/saboot && cd saboot && bash deploy/cloudrun.sh
```

[The script](../deploy/cloudrun.sh) asks for each key once, stores it in Google's Secret Manager, builds the container and prints the live link. Run it again to update.

`NVIDIA_API_KEY` is only for a hackathon demo with the made-up shop. Press Enter to skip it for anything else.

**Tested on a laptop with 2 processors and 2 GB:** the image is 915 MB and used about 360 MB of memory. Two spoken calls at the same time gave the right answers, with the first sound 3.4 to 4.3 seconds after the customer stopped.

**Why these settings**

- `--max-instances 1`: visitors' demo shops live in one server's memory. Two servers would not see each other's calls. This is the main limit of this version.
- `SABOOT_THREADS=1` (already in the image): with six threads on two processors, the voice took 4.8 seconds for a line that now takes 0.5.
- `--timeout 3600`: the default ends calls after 5 minutes.
- `--no-cpu-throttling`: keeps the processor on between requests, so the voice can load and traces are sent.
- `--min-instances 0`: it stops when nobody has used it for a while, so it costs nothing then, but the next visitor waits for it to start. Set it to 1 on judging day.

**Check it.** Open the link, start a call and say "मेरा केटल टूटा है". Then find the trace in Future AGI.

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
