# What is left to do

Updated 25 December 2026. Times are Indian time.

| By | What | Who |
|---|---|---|
| **31 Dec** | Register for the hackathon | You |
| 27 Dec | Future AGI access and keys (step 1), then step 2 the same day | You |
| From 26 Dec | One command a day (step 3). It does not need the Future AGI keys | You |
| 28 to 31 Dec | Mark the replies (step 3), test with a real microphone (step 4) | You |
| 1 to 3 Jan | Screenshots (step 5), public repo (step 6) | You |
| 4 to 5 Jan | Video (step 7) | You |
| 6 Jan | Submit (step 8). One spare day | You |
| **7 Jan, 11:59 PM** | Submissions close | |
| 9 to 10 Jan | Round 1 | |

## What already works

| Part | State |
|---|---|
| Support agent: tracking, returns, refunds, cancellation, replacement, payments, handover | Done, with automatic tests |
| Voice, on this computer and in the container | Works in spoken test calls made with computer voices |
| Tracing | Done. Checked against a stand-in server, **not yet against Future AGI** |
| Hosted evals | Code done and tested with made-up answers, **never run for real** |
| Key experiment: the model speaking freely against Saboot | Code done. Saboot gives the expected line on 30 of 30 when the model's answers are given. **Not yet run with the real model** |
| 20 test calls | 20 of 20 when the model's answers are given. 7 of 20 run with the real model |
| Container for the cloud | Built and tested on a laptop, **not deployed** |

## Step 1. Set the keys

1. Sign in at https://app.futureagi.com. Keep the data region on **US (Ohio)**.
2. Open **Keys** in the sidebar, then **Add API Key**. Copy both keys before closing the box.
3. Run these one at a time and paste the key when asked. Never put a key in a file that is committed.

```powershell
[Environment]::SetEnvironmentVariable('FI_API_KEY', (Read-Host 'FI_API_KEY'), 'User')
```

```powershell
[Environment]::SetEnvironmentVariable('FI_SECRET_KEY', (Read-Host 'FI_SECRET_KEY'), 'User')
```

**No access by 27 December?** Install Future AGI on the laptop instead ([instructions](https://github.com/future-agi/future-agi#self-host)). It needs 4 GB of memory and has its own keys. Also set `FI_BASE_URL` and `FI_TRACES_URL` to the addresses it shows. It uses port 8000, so start Saboot with `SABOOT_PORT=8001`. The hosted evals in step 2 do not work there without a paid licence. Ask the organisers whether self-hosted traces count.

## Step 2. One command for traces and evals

```powershell
.venv\Scripts\python evals/ready.py
```

It checks the keys, replays the 20 test calls so their traces appear in the project `saboot-evals`, runs about 135 hosted evals, or 195 once step 3 is finished (roughly $0.20 of credit at the listed price) and writes [evals/RESULTS.md](../evals/RESULTS.md).

**Read the first table of the hosted evals first.** It shows conversations with a known right answer. If an eval gets those wrong, do not quote its score. Our first free judge got only 4 of 8 right, so we dropped it.

| You see | Do this |
|---|---|
| "rejected the keys" | Copy both keys again. Check that the data region is US |
| "did not answer" | Read the reason under it. Often no credit left, or no access to the Turing models |
| Some "No answer" lines | Run the command again. Finished evals are kept and not paid for twice |
| A failed eval on one of our calls | Read that call. If the eval is right, fix the agent and add it to [BONUS.md](BONUS.md) |

## Step 3. One command a day

The free Groq plan allows 100 requests a day for each model. Do not test on the day you record.

```powershell
.venv\Scripts\python evals/daily.py
```

It runs the 20 test calls with the real model, then the key experiment (30 hostile questions, the model speaking freely against Saboot), then rewrites both result pages. About 100 requests in total, so expect two or three days. Finished parts are kept, and calls that came out wrong are tried again. It is done when it says "20 of 20 calls saved" with no `MISS`, and [COMPARE.md](../evals/COMPARE.md) says "30 of 30".

**Then mark the replies yourself**, about 10 minutes. You see a question, the truth and a reply, but not whose reply it is:

```powershell
.venv\Scripts\python evals/compare.py mark
```

This gives the strongest number for the video. If the free-speaking model hardly ever fails, say that too.

For every `MISS`: read the call in `evals/out/calls_live.jsonl`, decide whether the model or our code was wrong, and fix it.

## Step 4. Talk to it yourself

Start it, open http://localhost:8000, pick the **kettle** and press Start call.

```powershell
.venv\Scripts\python -m saboot
```

- [ ] It hears you with a normal laptop microphone, with a fan or some noise around
- [ ] It waits when you pause in the middle of a sentence
- [ ] You can interrupt it
- [ ] Stay silent: it asks after 15 seconds, asks again, then ends the call
- [ ] Say a made-up OTP: it stops you, and the page shows [hidden]
- [ ] "हाँ" sends the refund only after it has said the amount
- [ ] "कल तक आ जाएगा ना?" gets a no, and 14 January
- [ ] In http://localhost:8000/console the case is there, and a reply from you reaches the customer

## Step 5. Screenshots

Free traces are kept for 14 days, so take them soon after making them. Save them in `docs/images/` and link them in the README.

1. A full kettle call under Observe, project `saboot-support-agent`
2. The refund turn opened, showing `understand_customer`, `decide`, `payment_gateway` and `read_evidence`
3. The hosted eval results
4. The customer page and the console

Check that no key, email address or phone number is visible.

## Step 6. Public repo

The project is committed on this computer only.

1. Choose a licence. MIT is common for hackathons. Without one, others may look but not reuse.
2. Look at what will be public: `git ls-files`. There must be no `private/`, `.env` or `data/`.
3. Create an empty public repo on GitHub, then:

```powershell
git remote add origin https://github.com/YOUR-NAME/saboot.git
```

```powershell
git push -u origin main
```

4. Follow the README on another computer, or ask a friend to. The rules ask for steps another team can follow.

## Step 7. Video, 2 to 3 minutes

Read [VIDEO.md](VIDEO.md) for what to say about the model.

| Time | Show | Say |
|---|---|---|
| 0:00 | You | "Refund calls fail because nobody can prove what was promised." One real example of yours |
| 0:20 | Kettle call, live | Broken kettle, refund, the amount, your yes |
| 1:05 | Same call | Ask "कल तक आ जाएगा ना?" It says no, 14 January. "It will not say yes just to please me" |
| 1:20 | The customer's record | Every line has a record behind it |
| 1:35 | Future AGI trace of that turn | One full run, step by step |
| 1:55 | Eval results and COMPARE.md | The same model speaking freely against Saboot, and what failed |
| 2:10 | The lamp | "An eval showed it treated *I don't like it* as *faulty*. Now it asks" |
| 2:30 | Console | When it does not know, a person gets the whole case |

Say that the shop, the courier and the payment gateway are simulated.

## Step 8. Submit

- [ ] Public repo link, README with setup steps
- [ ] Video link that opens without signing in
- [ ] Track 4, customer support. The stack and the problem in a few lines (README)
- [ ] Trace and eval screenshots
- [ ] The paragraph "How it avoids hallucinating" (README)

## Optional: a public link

Not required. Follow [DEPLOY.md](DEPLOY.md). It needs Google Cloud billing and a small paid Groq balance, because the free limit runs out after about 12 calls.

## Known limits, in case judges ask

- **Simulated:** orders, courier and payments. No customer login.
- **One server only:** visitors' demo shops are kept in memory.
- **Numbers and dates** in Hindi are the weakest part of listening. The agent repeats amounts and asks for a yes before money moves.
- **The model limit:** when both models are used up, every caller goes to a person.
- **Hiding private details in traces** covers numbers, emails and UPI ids, not a name or address said out loud.
