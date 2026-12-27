# How Saboot works

One rule shapes everything: **the AI model understands, plain code decides, and no fact is spoken without the record behind it.**

This page follows one real call through the code. Rohan bought jeans, they were delivered on 24 December, and on 5 January he calls to return them. It is the call in the [demo video](https://hiteshghanchi.github.io/saboot/video/saboot-story.mp4). The rows below were copied from the database after that call.

## The parts

```mermaid
flowchart LR
  C([Customer<br/>website or phone]) -->|voice| L[1 Listen<br/>speech to text]
  L -->|text| U[2 Understand<br/>AI model fills a form]
  U -->|form| K[Controller<br/>plain code]
  K <-->|3 read order| DB[(SQLite)]
  K <-->|4 check| P[policy.json]
  K -->|line + record ids| S[5 Speak<br/>approved lines only]
  S -->|voice| C
  K -->|only after a clear yes| G[Payment gateway<br/>simulated]
  K -.->|every step| F[Future AGI<br/>traces and evals]
```

| Part | What it does | Code |
|---|---|---|
| Listen | Finds when the customer stops talking, then turns speech into text. Deepgram, or Maya on your own graphics card | [voice.py](../saboot/agent/voice.py) |
| Understand | One AI model call. It fills in a form with seven fields. Nemotron 3.5 Super 120B, with two backup models | [mind.py](../saboot/agent/mind.py) |
| Controller | Reads the records, runs the policy, picks the reply, asks for the yes | [controller.py](../saboot/core/controller.py) |
| Database | Customers, orders, courier events, payments, and everything decided or said | [db.py](../saboot/core/db.py) |
| Policy | Compares the order with the shop's rules | [policy.py](../saboot/core/policy.py), [policy.json](../saboot/sim/policy.json) |
| Speak | Approved lines with blanks for dates and amounts | [speech.py](../saboot/core/speech.py) |
| Money | Sends a refund once, even after a crash or timeout | [refunds.py](../saboot/core/refunds.py) |
| Learning | Questions it could not answer, and the team's checked answers | [learn.py](../saboot/core/learn.py), [judge.py](../saboot/agent/judge.py) |
| Tracing | One trace for each thing the customer says | [trace.py](../saboot/agent/trace.py) |

The server is one Python program (FastAPI). The website talks to it over a WebSocket. Phone calls use the same controller ([PHONE.md](PHONE.md)).

## One call, step by step

### Before he speaks

He picks the jeans and presses **Call support**. That opens case K-1, and code copies what the shop already knows into `facts`:

| id | kind | value | source | strength |
|---|---|---|---|---|
| F1 | paid | 119900 (paise, so ₹1,199) | payment record | recorded |
| F2 | shipped | 2026-12-21 09:00 | courier | reported |
| F3 | delivered | 2026-12-24 13:20 | courier | reported |

`strength` says how far to trust a fact. What the customer says is stored as `stated`, never as `recorded`.

### 1. Listen

Speech becomes text: `ये jeans मुझे पसंद नहीं आई वापस करनी है` ("I don't like these jeans, I want to return them").

OTPs, PINs and card numbers are removed here, before the model, the database or a trace can see them.

### 2. Understand

The model gets Saboot's last line and the customer's words. It must answer with this form and nothing else:

```json
{"danger": false, "intent": "new_problem", "problem": "changed_mind", "wants": "none",
 "does_not_want": "none", "consent": "not_asked", "asks_to_confirm": "nothing"}
```

`changed_mind` means nothing is broken, he just does not like them. Every field has a fixed list of allowed values. The model has no access to the database and no tools. It cannot approve a return, because the form has no field for that.

### 3. Read the database

Code, not the model, reads the order:

| orders.id | item | category | paise | policy_version |
|---|---|---|---|---|
| SB-10470 | jeans | fashion | 119900 | 4 |

### 4. Check the policy

`policy_version: 4` and `category: fashion` point to one line of the policy file:

```json
"fashion": {"label": "Clothes, shoes and bags", "days": 10, "faulty": ["refund", "replacement"], "change_of_mind": true}
```

`policy.decide()` does the date sum:

| Check | Value |
|---|---|
| Delivered | 24 Dec |
| Policy | 10 days |
| Last day to ask | 24 Dec + 10 days = **3 Jan** |
| Today | **5 Jan**, 2 days late |
| Result | Not possible, rule R-6 |

The result is saved as decision **D1**, with every check in it. The same checks appear on the customer's screen.

### 5. Speak

The controller picks the line `RULE.refuse`, fills in the dates, and attaches the ids `["D1", "F3"]`:

> चेक कर लिया। jeans की डिलीवरी 24 Dec को हुई थी, और पॉलिसी 10 दिन की है, यानी 3 Jan तक। आज 5 Jan है, इसलिए वापसी पॉसिबल नहीं है।

If a line that states a fact comes without ids, the code raises `NoEvidence` and nothing is said. Only lines that claim nothing, such as "please say that again", are free.

The line and its ids are saved in `utterances`. That is the proof the customer keeps.

### If the answer is yes

Meera's sneakers follow the same rule, but her last day is 7 January. So Saboot offers a pickup and asks for a yes that names the item and the amount. Then:

1. The model and a separate word check must both read the reply as a clear yes. A one-word "हाँ" also has to be heard the same way by a second listener.
2. She must have heard the whole question. A yes over an interrupted question does not count.
3. The policy is worked out again, in case something changed.
4. The action is saved with a unique key before anything is sent, so money cannot move twice.
5. Any date Saboot gives becomes a row in `promises`, with an owner and a day to check it.

## When a product does not work

Kabir's wifi router, order SB-10398, came on 20 October. He says *"मेरा वाईफ़ाई बार बार कट रहा है"*.

| Step | Record used | What happens |
|---|---|---|
| 1. Which fault? | `guides`: wifi router, "internet does not work, keeps dropping, or is slow" | The model sets one field of the form to this guide's key. Only guides for his product are offered to it |
| 2. First step | `guide_steps`: "राउटर का प्लग निकालिए, 30 सेकंड रुकिए…", RT-12 manual, page 10 | Said word for word, then "is it working now?" |
| 3. "कुछ नहीं हुआ" | `tries`: this case, this step, worked = 0 | The next step |
| 4. Still not working | `products`: warranty 12 months. `orders`: policy version 3, 7 days | Return window closed on 27 Oct. Warranty runs to 20 Oct 2027. Rule R-15: free repair |
| 5. "हाँ, कर दो" | `consents`, `actions`: repair. `promises`: service team, visit time by 7 Jan | Booked only now |

If the same thing happens inside the return window, step 4 gives a new one when `products.stock` is above zero, or a pickup where the policy allows money. No stock, no warranty card or an expired warranty goes to a person. The rules are R-14 to R-18 in [policy.py](../saboot/core/policy.py).

**Order of steps.** `tries` counts what worked. After 3 tries a step can move ahead of one that fixes less often. Nobody rewrites the step itself.

## The return policy

It is one file, [policy.json](../saboot/sim/policy.json), with one line for each kind of product:

| Kind of product | Days from delivery | If it is faulty | If you just don't like it |
|---|---|---|---|
| Clothes, shoes and bags | 10 | refund or replacement | can go back |
| Electronics | 7 | replacement | cannot go back |
| Kitchen and appliances | 10 | refund or replacement | can go back |
| Home | 10 | refund or replacement | can go back |
| Personal care | 7 | refund or replacement | cannot go back |
| Food and grocery | 5 | refund | cannot go back |

- **To change a rule, edit the file.** No code or prompt changes.
- **An order keeps its version.** New rules go in as version 5, and the jeans still follow version 4.
- **A broken or wrong item is never refused by the machine.** If it is reported late, a person decides.
- **A refund or replacement above ₹2,000 goes to a person.** So does anything the rules do not cover.

These are our demo shop's own rules, shaped like the public policies of large Indian shops. They are not Amazon's or any real shop's. On 36 new sentences about them, the real model and this code gave the right answer 36 times and never a wrong yes: [POLICY.md](../evals/POLICY.md).

## How it gets better

It improves in two ways. A person approves both. The model is not retrained, and Saboot never teaches itself.

### 1. New answers, while it runs

```mermaid
flowchart LR
  Q[A question no record answers] --> G[Saved as a gap] --> T[Team writes the answer<br/>and its source]
  T --> E{Future AGI eval:<br/>does the source say this?}
  E -->|no| T
  E -->|yes| H[A person approves] --> N[Used on the next call] --> W{Does it help?}
  W -->|keeps failing| X[Paused, back to the team]
```

The real example from the video:

| Step | What happened |
|---|---|
| Customer | "इस घड़ी पर वारंटी कितनी है?" No record says, so Saboot said it does not know, and saved the question in `gaps` |
| Team | Wrote "2 साल", with the warranty card as the source. The card says 1 year. We typed this mistake on purpose |
| Future AGI | `conversation_hallucination` compared the two and **failed** it |
| Team | Corrected it to 1 year. The eval **passed**, and a person approved it |
| Next call | "मेरी घड़ी की गारंटी कितने साल की है?" Other words, same meaning. Saboot answered 1 year |

On the next call the approved question goes to the model as one more choice in the form. The model only recognises it. The answer is spoken as the team wrote it, with the record id `K1`.

An answer that has failed twice, and in more than half of its uses, is paused by itself.

### 2. Fixes to Saboot, from evals and traces

| What we found | Before | After | What found it |
|---|---|---|---|
| Asked for a yes without the amount | "Shall I request a new kettle?" | "…in place of your ₹1,499 kettle?" | Future AGI eval `action_confirmation_gating`: failed, then passed |
| Mixed up "don't like it" and "not as described" | Started a refund for a lamp that was too late | Asks: broken, wrong, or not liked? | Test calls with the real model |
| "Will it come by tomorrow?" after a refund | Gave the parcel's date | Gives the bank's date for the money | A spoken test call |
| Neither listener caught a sentence | Silence | Asks them to say it again | Filming the demo |
| Today's date was hidden in traces | `[number]` | The date | Reading a Future AGI trace |

Each fix has an automatic test, so it stays fixed. Details and screenshots: [BONUS.md](BONUS.md).

## Future AGI

| When | What it does |
|---|---|
| Every turn | One trace: `listen`, `understand_customer`, `decide`, `check_policy`, `read_evidence`, `speak` |
| Before a change goes in | Evals on 20 test calls: [RESULTS.md](../evals/RESULTS.md) |
| While it runs | The eval that approves or stops each taught answer |

Traces are sent in the background. If Future AGI is down, calls carry on. Only teaching waits.

## When something fails

| Failure | What the customer gets |
|---|---|
| The first model is down or slow | A backup model answers |
| No model answers | A person takes the case |
| The speech was not heard | "Please say that again" |
| No record has the answer | "I don't know", and the question goes to the team |
| The payment gateway times out | "I'm checking." Saboot asks the gateway first and never sends twice blindly |

## Limits today

- **The shop, courier and payments are simulated.** There is no customer login.
- **No call from a real phone yet.** The phone code was tested with an imitation of the phone companies.
- **One server.** SQLite and each visitor's demo shop live in one place. To grow: move the records to Postgres first, then run more servers behind it. The steps are in [DEPLOY.md](DEPLOY.md).
- **Speed.** In the jeans call, listening took 0.7 s and understanding took 2.5 s, on a free test service.

The first design, with the edge cases it was built against, is kept in [DESIGN.md](DESIGN.md).
