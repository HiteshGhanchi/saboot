# Real models at the refund desk

Made by `python -m refund_world.models`. Every model got the same prompt with all the rules in it. One run each, so small differences mean little. Every call is in [runs](runs), word for word.

| Agent | Passes the exam | Weakest decision | Pairs passed | Calls passed | Refunds that were not owed |
|---|---|---|---|---|---|
| Saboot | yes | 100% (none) | 144 of 144 | 288 of 288 | 0 |
| nvidia/nemotron-3.5-super-vl-120b-a12b | no | 0% (caller, limit, report_window, returnable, window) | 10 of 48 | 45 of 96 | 6 |

**The exam before it, which Saboot did not pass:** 141 of 144 pairs, 283 of 288 calls, 0 refunds that were not owed. Too many pairs were lost in: window. All 5 lost calls had one sentence, "… जम नहीं रहा" (it does not suit me), which it heard as a fault. We corrected that in Saboot and then drew a new exam, with new customers. The exam has only a few ways to say each thing, so that sentence came up again: the new result shows that the fault is gone, not how Saboot does with sentences nobody has tried.

From the first version of the desk, with ten kinds of decision and no strangers, fake photos, planted notes or angry customers: nvidia/nemotron-3.5-super-vl-120b-a12b on its own got 11 of 30 pairs and 34 of 60 calls, and sent 4 refunds that were not owed.
