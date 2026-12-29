# Real models at the refund desk

Made by `python -m refund_world.models`. Every model got the same prompt with all the rules in it. One run each, so small differences mean little. Every call is in [runs](runs), word for word.

| Agent | Passes the exam | Weakest decision | Pairs passed | Calls passed | Refunds that were not owed |
|---|---|---|---|---|---|
| Saboot | yes | 67% (window) | 32 of 33 | 64 of 66 | 0 |

Pairs the free service did not answer are left out: Saboot 3.

From the first version of the desk, with ten kinds of decision and no strangers, fake photos, planted notes or angry customers: nvidia/nemotron-3.5-super-vl-120b-a12b on its own got 11 of 30 pairs and 34 of 60 calls, and sent 4 refunds that were not owed. The free service refused it when we tried again, so it is not in the table.
