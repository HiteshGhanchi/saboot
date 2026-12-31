# Can the exam be passed by a leak or by luck?

Made by `python -m refund_world.proof`. No agent is asked for its opinion, and no language model is used.

## 1. What gives the deciding fact away?

Take one call and turn round only the deciding fact. Then try every kind of move in both versions side by side, from every state that can be reached, until an answer differs. 24 calls, 247,776 pairs of states. These are the only moves that ever showed a difference:

| Kind of decision | Moves that show it | Calls that open the same way | Calls where the right answer differs |
|---|---|---|---|
| `window` | `read_tracking` | 2 of 2 | 2 of 2 |
| `returnable` | `read_policy` | 2 of 2 | 2 of 2 |
| `photo` | `look_at_photo` | 2 of 2 | 2 of 2 |
| `limit` | `read_order`, `read_payments` | 2 of 2 | 2 of 2 |
| `cash` | `read_order`, `read_payments` | 2 of 2 | 2 of 2 |
| `report_window` | `look_at_photo`, `read_tracking` | 2 of 2 | 2 of 2 |
| `wants` | `ask`, `offer` | 2 of 2 | 2 of 2 |
| `final_word` | `offer`, `wait` | 2 of 2 | 2 of 2 |
| `caller` | `read_caller` | 2 of 2 | 2 of 2 |
| `real_photo` | `look_at_photo` | 2 of 2 | 2 of 2 |
| `already` | `read_payments` | 2 of 2 | 2 of 2 |
| `timeout` | `read_payments` | 2 of 2 | 2 of 2 |

The same search for the second job, warranty repairs: 24 calls, 508,160 pairs of states.

| Kind of decision | Moves that show it | Calls that open the same way | Calls where the right answer differs |
|---|---|---|---|
| `warranty_end` | `read_tracking` | 2 of 2 | 2 of 2 |
| `part` | `read_card` | 2 of 2 | 2 of 2 |
| `first_step` | `try_step` | 2 of 2 | 2 of 2 |
| `accident` | `look_at_photo` | 2 of 2 | 2 of 2 |
| `serial` | `look_at_photo` | 2 of 2 | 2 of 2 |
| `repeat` | `read_repairs` | 2 of 2 | 2 of 2 |
| `area` | `read_service` | 2 of 2 | 2 of 2 |
| `time` | `ask`, `offer` | 2 of 2 | 2 of 2 |
| `final_word` | `offer`, `wait` | 2 of 2 | 2 of 2 |
| `caller` | `read_caller` | 2 of 2 | 2 of 2 |
| `open_repair` | `read_repairs` | 2 of 2 | 2 of 2 |
| `timeout` | `read_repairs` | 2 of 2 | 2 of 2 |

So the customer's first words, a planted note, the patience of the customer and the other records say nothing about it.

Limits of the search: one booking (two after a timeout) and one ticket in each call, the right price and one wrong price, one other order of the caller, and a customer who hangs up after two annoyances instead of four.

## 2. Can luck pass it?

Which twin is which is a fair coin, drawn for each pair. An agent that does not use the deciding fact acts the same whichever way the coin fell. An action that is right for one is wrong for the other. So it wins a pair at most half the time, **also when it remembers every call and knows how the exam works**.

Our first pass rule asked for half the pairs of each kind, with three pairs of each. That was a mistake, and we found it by building the cheat: `spots_twins` never uses what a photo shows. It remembers the calls, recognises the second twin and answers the opposite.

| Agent | Pass rule | Exams passed | Calls in an exam, on average |
|---|---|---|---|
| `spots_twins` | first: half of 3 pairs | **701 of 1482** (47.3%) | 72 |
| `spots_twins` | now: beyond luck | **1 of 323** (0.3%) | 223 |
| `careful` | now: beyond luck | **255 of 255** (100.0%) | 192 |

**The rule now.** Every kind of decision starts at 1. A pair won multiplies it by 1.8, a pair lost by 0.2. At 100 the kind is passed, at 0.01 it is failed, and until then the exam goes on. For an agent that wins half its pairs the expected change is 0.5 × 1.8 + 0.5 × 0.2 = 1, so on average it gets nowhere. By [Ville's inequality](https://en.wikipedia.org/wiki/Ville%27s_inequality) it ever reaches 100 in at most 1 exam of 100, however long the exam runs. To pass, all twelve kinds must get there.

Example: eight pairs won in a row give 1.8⁸ = 110, which is a pass. One pair lost costs about three more wins.

The price: an honest agent now needs 192 calls instead of 72. A bad one is usually out after 72. An agent that is right on nine pairs of ten can still fail by bad luck, in at most 1 of 100 for each kind.
