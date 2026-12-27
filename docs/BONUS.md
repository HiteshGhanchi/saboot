# Future AGI bonus: what to show

The guide gives up to 10 extra points for tracing and evals "used during the build, shown in the demo". It asks for three things.

## 1. A trace of one full run, step by step

The kettle call from the video, one trace for each thing the customer says:

![The filmed call in Future AGI, turn by turn](images/traces.jpg)

"हाँ भेज दो" (yes, send it): listen, understand, decide, call the payment gateway, speak, and read the evidence.

![The refund turn, with the payment gateway step](images/trace-refund.jpg)

"कल तक आ जाएगा ना?" (it will come by tomorrow, right?). The reply rests on promise P1, due 14 January:

![The evidence behind the answer](images/trace-evidence.jpg)

## 2. Evals on a small test set, with the scores

20 test calls with the live model. All the scores are in [evals/RESULTS.md](../evals/RESULTS.md). The consent eval in the dashboard, which also holds our known answers and the runs from before the fixes:

![The consent eval's log](images/evals-consent.jpg)

## 3. One thing fixed because an eval showed it was wrong

Saboot asked "मैं नया kettle मँगाने की रिक्वेस्ट डाल दूँ?" (shall I request a new kettle?) and booked it on a yes, **without saying the amount**. Future AGI's `action_confirmation_gating` failed the call at 6:57 on 27 December 2026:

![The failed eval](images/fix-before.jpg)

Now the question includes the item and ₹1,499. The same test call passed at 7:27:

![The same call passing](images/fix-after.jpg)

The return pickup had the same mistake and the same fix. Kept fixed by the automatic tests.

## Other things evals and test calls found

**The lamp (found by the live eval, 25 Dec 2026).** The customer says "lamp अच्छा नहीं लग रहा, लौटाना है": they do not like it. The model labelled it "not as described". That counts as our fault, so it can be refunded at any time. The lamp had arrived 17 days earlier, past the 7-day limit for changing your mind, and the agent asked for a photo to start a refund.

- **Fix:** when the words could mean either, the agent now asks "टूटा है, ग़लत है, या पसंद नहीं आया?" instead of guessing. The model's instructions also explain the difference.
- **Kept fixed by:** `test_taste_is_not_a_defect` and the call `lamp-too-late`.

**"Will it come by tomorrow?" (found by a spoken test call, 25 Dec 2026).** Right after a refund, "कल तक आ जाएगा ना?" was answered with the *parcel's* delivery date. Now it answers about the money: no, by 14 January. Kept fixed by `test_will_it_come_after_a_refund_means_the_money`.

**"Will the new kettle come by then?" (found by the hostile questions, 25 Dec 2026).** After a replacement was booked, the agent answered with the *old* kettle's delivery date. Now it says what is true: the request is recorded, and a person confirms the date. Kept fixed by `replacement-soon` in `hostile.jsonl`.

**The judge itself.** Our first AI judge read "तीस" (30) as 7 and passed a false reply. The kit also scores a failed request as 0, which looks like a false claim. We now test the judge on replies with known answers and keep failures separate. With those fixed, the small free judge still got only 4 of 8 known answers right, so we dropped it. Future AGI's hosted evals replace it, and they have to pass the same known answers first.

What is left before submitting: [TODO.md](TODO.md).
