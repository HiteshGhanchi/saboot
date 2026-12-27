# What is left to do

Updated 27 December 2026. Times are Indian time.

| By | What | Who |
|---|---|---|
| 31 Dec | Watch both videos once with sound. They are in [docs/video](video) and linked from the README | You |
| 3 Jan | Talk to it yourself (below), and call it from your phone ([PHONE.md](PHONE.md)) | You |
| Done | Submitted on 27 December. It can be edited until the deadline. The text is in [SUBMISSION.md](SUBMISSION.md) | |
| **7 Jan, 11:59 PM** | Submissions close | |
| 9 to 10 Jan | Round 1: walk a mentor through it | You |
| 16 Jan | Final round | |

## What already works

| Part | State |
|---|---|
| Support agent: tracking, returns, refunds, cancellation, replacement, payments, handover | Done, with automatic tests |
| Products that do not work | Help steps, then replacement, pickup, warranty repair or a person. 39 of 39 sentences right with the real model ([FIXES.md](../evals/FIXES.md)), and two spoken calls right. Added after the videos and the Future AGI scores |
| Voice | Works in spoken calls made with computer voices. Not yet tried with a person's voice |
| Phone calls | Code done and tested with an imitation of the phone companies. **No call from a real phone yet** |
| Tracing and hosted evals | Working with Future AGI. Four evals of the comparison have no answer yet because of its rate limit |
| 20 test calls | 20 of 20 with the real model, played again on 27 December with the new return rules. The Future AGI scores in RESULTS.md are from the run before that |
| Return rules | 35 of 36 sentences right with the real model, and never a wrong yes ([POLICY.md](../evals/POLICY.md)) |
| Teaching new answers | Done and filmed: a wrong answer stopped by Future AGI, the right one used on the next call |
| Comparison: the model speaking freely against Saboot | Run. Both do well, so do not claim Saboot is more truthful |
| Live link | On one small AWS server: https://saboot.3-111-115-131.sslip.io. Tested with spoken calls from a computer voice, the last two on 27 December with the help steps |

**To run the evals again:** `.venv\Scripts\python evals/ready.py`. It costs 1 of the 2,000 free credits for each new eval, and finished ones are not paid for twice. `evals/daily.py` plays the calls again without using credits.

**Optional, 10 minutes:** mark the comparison replies yourself with `.venv\Scripts\python evals/compare.py mark`.

## Talk to it yourself

Start it, open http://localhost:8000/shop, pick the **kettle** and press Call support.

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

## The live link

- [ ] Before 9 January: make one call on it, and check that Nemotron answered
- [ ] After the final: delete the server with `bash deploy/ec2.sh delete`, and take the link out of the README. It costs about $0.72 a day until then

How it was set up: [DEPLOY.md](DEPLOY.md). It uses free model services. If both reach their limit, callers go to a person.

## Known limits, in case judges ask

- **Simulated:** orders, products, manuals, the service team, courier and payments. No customer login.
- **One server only:** visitors' demo shops are kept in memory.
- **Numbers and dates** in Hindi are the weakest part of listening. The agent repeats amounts and asks for a yes before money moves.
- **The model limit:** when both models are used up, every caller goes to a person.
- **Hiding private details in traces** covers numbers, emails and UPI ids, not a name or address said out loud.
