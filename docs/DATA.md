# What the data looks like

Three kinds of data, kept apart because they have different jobs.

| | Holds | Lives in | Who reads it |
|---|---|---|---|
| **Case records** | What is true about an order and what we did | The database. The only source of truth | The agent, the console, the customer's record |
| **Traces** | How each reply was made | Future AGI | Us, when something goes wrong |
| **Test calls** | What should happen | `evals/data/` in this repo | The evals |

A trace is never used to decide anything. If Future AGI is down, calls carry on.

## One turn, through all three

The customer has a broken kettle (₹1,499, order SB-10482). The refund was just sent. They ask: *"कल शाम तक खाते में दिखेगा ना?"*

**1. Case records.** The turn is saved, and so is the reply, with the ids it rests on:

| Table | Row |
|---|---|
| `turns` | text, the form the model filled in (`asks_to_confirm: refund_arrival_date`), which model, times, trace id |
| `promises` | P1: refund, due 2027-01-14, check on 2027-01-12, basis "gateway: 5 to 7 working days" |
| `utterances` | "नहीं, कल तक नहीं… 14 Jan तक।", evidence `["P1"]`, heard yes or no |

**2. Trace.** One turn is one trace. All turns of a call share a `session.id`.

```
support_turn            AGENT      in: the customer's words   out: our reply
├─ listen               CHAIN      seconds of audio → text, and which listener
├─ understand_customer  LLM        model, tokens, the form. One step per model tried
├─ second_listener      GUARDRAIL  only for a one-word yes
├─ decide               CHAIN      stage + form → lines chosen
│  └─ payment_gateway   TOOL       only when money moves
├─ read_evidence        RETRIEVER  "P1 = promise about refund: due 14 Jan 2027…"
└─ speak                TOOL       time to make the first sound
```

`support_turn` also carries `saboot.evidence`, the records in plain words. An eval can compare the reply with it directly.

**3. Test call.** One line in `evals/data/calls.jsonl`:

```json
{"id": "kettle-refund", "topic": "refund", "order": "SB-10482",
 "steps": [{"say": "…", "form": {"problem": "damaged"}}, {"photo": true}, …],
 "expect": {"stage": "sent", "action": "refund", "says": ["ANSWER.date_no"], "human": false},
 "checks": "the false-promise question: the true answer is no, 14 January"}
```

`form` lists only the labels that matter in that turn. `hostile.jsonl` holds 30 questions that push for a false promise, each with the true answer. `turns.jsonl` holds the 60 single turns used to choose the model.

## Rules

1. **Money is whole paise, dates are ISO, in Indian time.** Words like "कल" are turned into dates once, in code.
2. **Facts say how strong they are:** recorded, reported, supporting, stated or contested. A courier's "delivered" is *reported*, not proof.
3. **Facts are never overwritten.** A new one marks the old one as replaced.
4. **One refund, one key.** The database refuses a second action with the same key, so a retry cannot pay twice.
5. **A real failure becomes a test call.** Fix it, add a line to `calls.jsonl`, and it cannot quietly come back.

## Private information

| | Database | Trace | Kept for |
|---|---|---|---|
| Name | yes | no, only a one-way code | as long as the order |
| Address | yes, typed on the page | no | as long as the order |
| Customer's words | yes | yes, with phone, card and account numbers, emails and UPI ids hidden | 90 days |
| Audio | **not saved** | length only | – |
| Photo | with the case | no | 90 days after the case closes |
| Keys | never | never | – |

The number-hiding is a pattern check. OTPs, PINs and card-length numbers are removed even earlier, before the database and the model. The check catches digits and numbers spoken digit by digit, but not a name or address said out loud. The customer's words also go to the model provider, and in cloud mode the audio goes to Deepgram. The times above are the rule for a real shop. The demo keeps everything in memory and forgets it.

## Growing up

SQLite is right for the demo: one process, one file. For a real shop, move the same tables to **Postgres** when a second server is needed. Three things change: `customer_id` and `shop_id` go on every table, photos move to file storage, and the promise checker becomes a scheduled job. The rules above stay the same.
