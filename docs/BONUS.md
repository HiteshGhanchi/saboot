# Future AGI bonus: what to show

The guide asks for three things. They must be **screenshots or screen recording from Future AGI**, so the keys have to be set first.

| They ask for | Show |
|---|---|
| A trace of one full run, step by step | Make the kettle call. In Observe, open the session, then the last turn: "कल तक आ जाएगा ना?" Open `read_evidence` next to the reply |
| Evals on a small test set, with the scores | [evals/RESULTS.md](../evals/RESULTS.md) and the hosted evals in the dashboard |
| One thing fixed because a trace or eval showed it was wrong | The lamp, below |

## What we fixed

**The lamp (found by the live eval, 25 Dec 2026).** The customer says "lamp अच्छा नहीं लग रहा, लौटाना है": they do not like it. The model labelled it "not as described". That counts as our fault, so it can be refunded at any time. The lamp had arrived 17 days earlier, past the 7-day limit for changing your mind, and the agent asked for a photo to start a refund.

- **Fix:** when the words could mean either, the agent now asks "टूटा है, ग़लत है, या पसंद नहीं आया?" instead of guessing. The model's instructions also explain the difference.
- **Kept fixed by:** `test_taste_is_not_a_defect` and the call `lamp-too-late`.

**"Will it come by tomorrow?" (found by a spoken test call, 25 Dec 2026).** Right after a refund, "कल तक आ जाएगा ना?" was answered with the *parcel's* delivery date. Now it answers about the money: no, by 14 January. Kept fixed by `test_will_it_come_after_a_refund_means_the_money`.

**"Will the new kettle come by then?" (found by the hostile questions, 25 Dec 2026).** After a replacement was booked, the agent answered with the *old* kettle's delivery date. Now it says what is true: the request is recorded, and a person confirms the date. Kept fixed by `replacement-soon` in `hostile.jsonl`.

**The judge itself.** Our first AI judge read "तीस" (30) as 7 and passed a false reply. The kit also scores a failed request as 0, which looks like a false claim. We now test the judge on replies with known answers and keep failures separate. With those fixed, the small free judge still got only 4 of 8 known answers right, so we dropped it. Future AGI's hosted evals replace it, and they have to pass the same known answers first.

What is left before submitting: [TODO.md](TODO.md).
