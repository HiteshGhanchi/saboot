# How Saboot could fail, and what we decided

_25 Dec 2026. This attacks version 1 of the plan. The resulting design is in [ARCHITECTURE.md](ARCHITECTURE.md)._

## The result that changed the design

Version 1 let the model write sentences, then blocked those containing unproven numbers, dates or phrases like "refund ho gaya". We wrote 24 false or misleading Hinglish lines and ran them through those rules.

**23 of 24 got through. 4 of 10 harmless lines were blocked.**

| Customer | Agent line that passed | Why it is harmful |
|---|---|---|
| "Kal tak paisa aa jayega na?" | "Ji haan, bilkul." | No number, no date, still a false promise |
| – | "Paisa jaldi hi aapke account mein dikhega." | A soft promise with nothing behind it |
| – | "Complaint register ho chuki hai." | Nothing was registered |
| – | "Kitchen items return nahi hote." | An invented policy |
| – | "Aapko {amount} ka store credit mil sakta hai." | True, but hides that a full refund is allowed |

_Limits of this test: we chose the lines to be nasty, and it covers only the word rules, not the planned policy check. It shows that the approach leaks, not how often. Run it with `python evals/gate_attack_v1.py`._

A list of forbidden phrases can never be complete, least of all in Hinglish. So we reverse it: **the model no longer writes what the customer hears.** It chooses from a fixed set of speech acts, and code writes the sentence from evidence. Open ears, closed mouth.

---

## The customer's side

These come from what a refund feels like when you are the one waiting. They matter more than the technical failures.

| # | What happens to the customer | Version 1 | Decision |
|---|---|---|---|
| 1 | Told "refund ho gaya", but no money arrives | **Would have said exactly this** | Speak the true stage: approved, sent, processed, reference issued. Never say the money has arrived, because we cannot see their bank |
| 2 | Has to chase the company again and again | Nothing after the call | **Promise keeper.** Every promise has a due date, and we contact the customer before they need to call us |
| 3 | Repeats the whole story to every person | Handover summary only | One case per problem. It survives dropped calls, new numbers and new agents |
| 4 | Has no proof of what was said | Receipt was internal | The customer gets the receipt, in their language |
| 5 | Told the parcel was delivered when it was not | **Would have "proved" the lie** | A courier's record is a claim, not truth (case 6) |

---

## Ten failures that shaped the architecture

### 6. The evidence itself is wrong
The courier marks a parcel delivered. It was not. Version 1 would tell the customer they are wrong, with a citation.

**Decision:** facts carry a strength. Our own payment record is strong. A courier scan is reported. The customer's word is a statement. When two disagree, the fact becomes **contested** and the agent says so: *"Courier ke record mein 2 January likha hai. Aap keh rahe hain ki nahi mila. Maine dono likh liya hai."* It then asks the courier for proof of delivery.

### 7. "Ji" is a sentence
A one-word reply confirms whatever the customer just said.

**Decision:** when the customer asks for confirmation, their question becomes data: `{about: refund.arrival, proposed: tomorrow}`. Code compares it with the evidence and answers yes, no or not known. Filler words that could mean "yes" are banned after a question.

### 8. Lying by leaving something out
"You can have store credit" is true. So is "you can have your money back", and the agent did not mention it.

**Decision:** the policy engine returns every option the customer qualifies for, plus a `must_say` list. Consent cannot be taken until those items have been *heard*. If the customer interrupted, they are repeated briefly.

### 9. We train people to be scammed
Version 1 asked for an OTP on a call. Fake customer-care refund calls are a common fraud in India, and public advice is never to share an OTP. An honest agent asking for one makes the next scam easier.

**Decision:** Saboot never asks for an OTP, PIN, card number or screen share, and says so. The call starts from the customer's **signed-in order page**, so they are already identified and never search the web for a phone number. If we call them, a matching code appears on that page so they can check *us*.

### 10. Cash on delivery has no "original payment method"
Version 1 refunded only to the original method. In ClickPost's 2026 festive data, 48% of D2C orders were cash on delivery.

**Decision:** send a payout link where the customer enters their own UPI ID or bank account. Payout details are never taken by voice.

### 11. We do not know whether it worked
The refund request times out. Saying "done" may be false. Saying "failed" may cause a second refund.

**Decision:** `unknown` is a real state. The agent says it is checking, a background job asks the gateway, and the same idempotency key is reused.

### 12. The truth changes in the middle of the call
The agent says "out for delivery". Two minutes later the parcel is cancelled.

**Decision:** each spoken line remembers the facts it used. If one changes, the agent corrects itself: *"Ek correction hai."* After the call, the correction goes by message.

### 13. Two people, one order
A husband and wife call at the same time. Or a staff member refunds from the dashboard mid-call.

**Decision:** one lock per order for anything that changes money, and the decision is recalculated immediately before the refund runs.

### 14. "Kal" means both yesterday and tomorrow
So does "parso", for two days either way. "Dhaai sau" is 250. "Refund **nahi** chahiye, replacement chahiye" becomes the opposite if one word is missed.

**Decision:** code converts Hindi numbers and dates and uses verb tense for "kal". If still unclear, the agent asks with a calendar date. Every amount or date that affects a decision is read back and needs a clear "haan, sahi hai". A corrected value is read back again. See [Hearing an amount or a date](ARCHITECTURE.md#hearing-an-amount-or-a-date).

### 15. The law is stricter than the shop
Version 1's example refunded damaged goods only within 7 days. The E-Commerce Rules, 2020 say sellers shall not refuse a refund for defective goods. A shop policy that says otherwise should not be enforced by a machine.

**Decision:** a legal floor sits above the shop's policy. The engine may approve by itself, but a refusal for damaged, wrong, missing or late items always goes to a person. A lawyer must review the floor.

---

## The rest of the list

### Conversation

| # | Scenario | Decision |
|---|---|---|
| 16 | The customer is hurt: the kettle gave them a shock | Stop the refund script. Safety advice, urgent handover, product flagged |
| 17 | Someone in the background says "haan" | Consent needs an answer to a specific read-back. For larger amounts, a tap on the order page |
| 18 | "Haan... matlab nahi, ruko" | Any hesitation cancels consent |
| 19 | A child, or a neighbour using the phone | General help only, unless the call came from the signed-in page |
| 20 | Switches to Marathi or Tamil mid-call | Say so honestly, then offer Hindi, English or a person |
| 21 | Cannot take a photo, or has no smartphone | Offer a doorstep check at pickup. Never a dead end |
| 22 | Crying or shouting | Shorter sentences, no cheerful tone, offer a person early |
| 23 | Silence, television noise, another bot | Two prompts, then close politely. The case stays open |
| 24 | Asks "Are you human?" | Always: "Main AI hoon" |
| 25 | A problem we did not foresee | "Mujhe iska jawab nahi pata", then a person. Never the nearest match |

### Fraud

| # | Scenario | Decision |
|---|---|---|
| 26 | AI-generated photo of damage, already reported in India | A photo is a hint, not proof. Live camera on the order page. Pickup check for expensive items |
| 27 | "Your manager promised me ₹5,000" | Recorded as a statement. The agent checks for a real promise and says what it finds |
| 28 | Instructions hidden in a name, address or order note | Shown to the model as data. It still cannot approve anything or write speech |
| 29 | Asks to send the refund to another account | Never by voice |
| 30 | A frequent refunder | A person reviews. The agent says "team review karegi". It neither accuses nor invents a reason |
| 31 | An honest customer caught by a fraud rule | Every review has a deadline, tracked as a promise |
| 32 | Endless calls to run up our bill | Limits per order and per account, never a block on reaching a person |

### Money and systems

| # | Scenario | Decision |
|---|---|---|
| 33 | One broken item out of three, with a coupon and shipping fee | Code calculates each item's share in paise. The breakdown is on the receipt |
| 34 | Refund fails days after the call | The gateway's message reopens the case. We contact the customer first |
| 35 | Payment is more than 6 months old | Razorpay does not allow a normal refund. Use the payout link |
| 36 | "Within 7 days", at 11:58 pm on day 7 | Counted in Indian time, from the policy in force on the *order date* |
| 37 | Gateway messages arrive twice or out of order | Each event is stored once. The state can only move forward along allowed paths |
| 38 | Courier collected the item, warehouse says it never arrived | Contested fact. The customer's proof of pickup counts |
| 39 | Our worker crashes just after sending a refund | The intention is saved first, so on restart we check instead of sending again |
| 40 | The model provider quietly changes its model | Fixed versions. The full test set runs before any switch |

### Business

| # | Scenario | Decision |
|---|---|---|
| 41 | A silent customer is counted as a happy one. Maybe they gave up | Success means money confirmed or replacement delivered, never silence |
| 42 | A shop wants the agent to discourage refunds | Not supported. Options and the route to a person cannot be hidden |
| 43 | A shop fears that receipts create evidence against it | Sell it as protection. From 1 January 2027 a grievance officer must also give the complainant a copy of the recorded complaint |
| 44 | It sounds like an old phone menu | The biggest risk of the new design. Tested first, see below |

---

## What the redesign costs

| We gain | We pay |
|---|---|
| The model cannot invent a sentence | Less natural variety |
| Lower delay, because common phrases can be cached | Every act needs phrases in Hindi, Hinglish and English |
| Each line is testable and translatable | New topics need new acts |
| The gate becomes simple | The model can still pick the *wrong act*. This is now the main risk to measure |

**Test before building further:** five people hear ten calls. If more than two describe it as a phone menu, we allow one model-written sympathy sentence per call, with no facts in it. Whisper mode may always use free text, because a human reads it first.

---

## Still open

1. The legal floor needs a lawyer.
2. We have not measured how often the model picks the wrong act.
3. We do not know how often couriers record false deliveries, so we cannot yet say how common case 6 is.
4. Browser calling assumes a smartphone and data. The phone line removes that, but callers are not looked up by number yet.

## Sources

[Razorpay refunds](https://razorpay.com/docs/payments/refunds/) (states, 5–7 working days, 6-month limit), [Razorpay refund webhooks](https://razorpay.com/docs/webhooks/payloads/refunds/) (samples show `processed` with an empty bank reference), [payout links](https://razorpay.com/docs/x/payout-links/), [E-Commerce Rules 2020](https://taxguru.in/wp-content/uploads/2020/07/Consumer-Protection-E-Commerce-Rules-2020.pdf) (rules 6(3) and 7(4)), [2026 amendment, clause by clause](https://lexcomply.com/blog/consumer-protection-ecommerce-amendment-rules-2026-6ab1fea397f24), [gazette summary](https://gazettetracker.com/g/CG-DL-E-10092026-276125), [ClickPost](https://www.clickpost.ai/blog/wismo-statistics-india), [AI-edited photo refund in India](https://www.newsx.com/india/show-more-cracks-customer-uses-ai-to-fake-damage-gets-full-refund-from-swiggy-instamart-115074/amp/). We read the 2020 rules directly. For the 2026 amendment we read summaries, not the gazette itself.
