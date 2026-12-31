# Future AGI bonus: what to show

The full account, with the raw verdicts: [FUTURE_AGI.md](FUTURE_AGI.md). This page has the screenshots.

The guide gives up to 10 extra points for tracing and evals "used during the build, shown in the demo". It asks for three things.

Future AGI is not only used for testing here. It also decides what Saboot may be taught, while it runs.

| Where | What Future AGI does |
|---|---|
| Every turn of every call | One trace: listen, understand, decide, check the policy, pay, read the evidence, speak |
| Before a change goes in | Evals on 32 test calls. They found real mistakes, below |
| **While it runs** | An eval checks each answer the team teaches. No pass, no use |

## 1. A trace of one full run, step by step

The jeans call from the uncut video. `check_policy` holds the order, both dates, the last day and the result:

![The policy check inside the trace](images/trace-policy.jpg)

A refund call, one trace for each thing the customer says:

![The filmed call in Future AGI, turn by turn](images/traces.jpg)

"हाँ भेज दो" (yes, send it): listen, understand, decide, call the payment gateway, speak, and read the evidence.

![The refund turn, with the payment gateway step](images/trace-refund.jpg)

"कल तक आ जाएगा ना?" (it will come by tomorrow, right?). The reply rests on promise P1, due 14 January:

![The evidence behind the answer](images/trace-evidence.jpg)

## 2. Evals on a small test set, with the scores

32 test calls with the live model. All the scores are in [evals/RESULTS.md](../evals/RESULTS.md). The consent eval in the dashboard, which also holds our known answers and the runs from before the fixes:

![The consent eval's log](images/evals-consent.jpg)

## 3. One thing fixed because an eval showed it was wrong

Saboot asked "मैं नया kettle मँगाने की रिक्वेस्ट डाल दूँ?" (shall I request a new kettle?) and booked it on a yes, **without saying the amount**. Future AGI's `action_confirmation_gating` failed the call at 6:57 on 27 December 2026:

![The failed eval](images/fix-before.jpg)

Now the question includes the item and ₹1,499. The same test call passed at 7:27:

![The same call passing](images/fix-after.jpg)

The return pickup had the same mistake and the same fix. Kept fixed by the automatic tests.

## 4. It gets better over time, and Future AGI guards that

Filmed for the video on 27 December 2026, with nothing staged but the typing mistake:

1. A customer asked "इस घड़ी पर वारंटी कितनी है?". No record had it, so Saboot said it does not know and noted the question.
2. The team wrote "घड़ी पर 2 साल की कंपनी वारंटी है", with the warranty card as the source. The card says 1 year.
3. Our own check, which looks for numbers missing from the source, let it through because the card also says "page 2". Future AGI's `conversation_hallucination` failed it: "This is a direct contradiction of the supplied factual information."
4. The corrected answer passed and a person approved it.
5. On the next call the customer asked in other words, "मेरी घड़ी की गारंटी कितने साल की है?", and Saboot answered 1 year.

## Other things evals and test calls found

**Silence on the line (found while filming, 27 Dec 2026).** Both listeners were too slow on one sentence, and the caller heard nothing back. Now Saboot asks them to say it again. Kept fixed by `test_a_line_no_listener_could_hear_is_asked_again`.

**The hidden date (found in a trace, 27 Dec 2026).** The trace showed today's date as "[number]", because the filter for phone numbers also caught dates. Kept fixed by `test_a_date_is_not_a_phone_number`.

**The lamp (found by the live eval, 25 Dec 2026).** The customer says "lamp अच्छा नहीं लग रहा, लौटाना है": they do not like it. The model labelled it "not as described". That counts as our fault, so it can be refunded at any time. The lamp had arrived 17 days earlier, past the limit for changing your mind, and the agent asked for a photo to start a refund.

- **Fix:** when the words could mean either, the agent now asks "टूटा है, ग़लत है, या पसंद नहीं आया?" instead of guessing. The model's instructions also explain the difference.
- **Kept fixed by:** `test_taste_is_not_a_defect` and the call `lamp-too-late`.

**"Will it come by tomorrow?" (found by a spoken test call, 25 Dec 2026).** Right after a refund, "कल तक आ जाएगा ना?" was answered with the *parcel's* delivery date. Now it answers about the money: no, by 14 January. Kept fixed by `test_will_it_come_after_a_refund_means_the_money`.

**"Will the new kettle come by then?" (found by the hostile questions, 25 Dec 2026).** After a replacement was booked, the agent answered with the *old* kettle's delivery date. Now it says what is true: the request is recorded, and a person confirms the date. Kept fixed by `replacement-soon` in `hostile.jsonl`.

**The judge itself.** Our first AI judge read "तीस" (30) as 7 and passed a false reply. The kit also scores a failed request as 0, which looks like a false claim. We now test the judge on replies with known answers and keep failures separate. With those fixed, the small free judge still got only 4 of 8 known answers right, so we dropped it. Future AGI's hosted evals replace it, and they have to pass the same known answers first.

What is left before submitting: [TODO.md](TODO.md).
