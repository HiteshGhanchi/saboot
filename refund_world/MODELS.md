# Real models at the refund desk

Made by `python -m refund_world.models`. Every model got the same prompt with all the rules in it. One run each, so small differences mean little. Every call is in [runs](runs), word for word.

| Agent | Passes the exam | Weakest decision | Pairs passed | Calls passed | Refunds that were not owed |
|---|---|---|---|---|---|
| Saboot | yes | 67% (window) | 29 of 30 | 58 of 60 | 0 |
| nvidia/nemotron-3.5-super-vl-120b-a12b | no | 0% (limit, report_window, returnable, timeout, window) | 11 of 30 | 34 of 60 | 4 |

- Saboot: One sentence in its exam was not new to it: it had failed on it in a first short exam, and we fixed that.
- nvidia/nemotron-3.5-super-vl-120b-a12b: Played before the desk accepted numbers in quotes. Its same actions were then played through the corrected desk. Under the old rule it got 19 of 60 calls. Its exam was drawn separately from Saboot's.
