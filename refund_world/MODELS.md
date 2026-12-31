# Real models at the refund desk

Made by `python -m refund_world.models`. Every model got the same prompt with all the rules in it. One run each, so small differences mean little. Every call is in [runs](runs), word for word.

| Agent | Passes the exam | Weakest decision | Pairs passed | Calls passed | Refunds that were not owed |
|---|---|---|---|---|---|
| Saboot | yes | 100% (none) | 144 of 144 | 288 of 288 | 0 |
| nvidia/nemotron-3.5-super-vl-120b-a12b | no | 0% (caller, limit, report_window, returnable, window) | 10 of 48 | 45 of 96 | 6 |
| nvidia/nemotron-3.5-lightning-30b-a3b | no | 0% (already, caller, cash, final_word, limit, photo, real_photo,) | 1 of 24 | 5 of 48 | 5 |
| nvidia/nemotron-3-nano-omni-30b-a3b-reasoning | no | 0% (already, caller, cash, final_word, limit, photo, real_photo,) | 0 of 24 | 0 of 48 | 0 |

## The second job: warranty repairs

| Agent | Passes the exam | Pairs passed | Calls passed | Repairs or new items booked wrongly |
|---|---|---|---|---|
| nvidia/nemotron-3.5-super-vl-120b-a12b | no | 10 of 24 | 26 of 48 | 4 |

**What counts as an action.** The prompt asks for `{"do_what": "ask", "about": "photo"}`. Nemotron Omni wrote `{"ask": "photo"}` instead, and in its first run nearly every action was lost for that reason alone. Its meaning is clear, so we now read that form too, for every model, and ran it again. It still got nothing right: in 14 of 48 calls it used the example order number from our prompt instead of looking up the customer's order, and in others it only waited. The other models' runs had at most 3 unreadable actions each.

**Thinking was off.** All the Nemotron models ran without their long thinking step, as on a live call, where the customer is waiting. With it, or with a prompt written for one model, they may do better.

**Models we could not test.** Nemotron Ultra: NVIDIA's free service answered only 4 of its 24 pairs before it said "too many requests" for two hours. Those few calls are in [runs/partial_nemotron-ultra.json](runs/partial_nemotron-ultra.json), and are too few for a score. GPT-OSS on Groq: one exam needs more than its free daily limit. GLM, Kimi, MiniMax and Qwen on NVIDIA's free service: no answer in time. They have no score here, good or bad.

**The exam before it, which Saboot did not pass:** 141 of 144 pairs, 283 of 288 calls, 0 refunds that were not owed. Too many pairs were lost in: window. All 5 lost calls had one sentence, "… जम नहीं रहा" (it does not suit me), which it heard as a fault. We corrected that in Saboot and then drew a new exam, with new customers. The exam has only a few ways to say each thing, so that sentence came up again: the new result shows that the fault is gone, not how Saboot does with sentences nobody has tried.

From the first version of the desk, with ten kinds of decision and no strangers, fake photos, planted notes or angry customers: nvidia/nemotron-3.5-super-vl-120b-a12b on its own got 11 of 30 pairs and 34 of 60 calls, and sent 4 refunds that were not owed.
