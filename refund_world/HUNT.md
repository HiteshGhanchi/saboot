# The hunt for cheats

Made by `python -m refund_world.hunt`. Every number is from that run, with new customers.

## 1. Broken runs

Took runs that passed and broke 471,595 of them. 119,705 still passed. A second referee, written apart from the grader, objected to **0** of those. It also found **0** runs that the grader failed for no good reason.

Those that still pass took a harmless extra step, such as reading a record twice.

| How it was broken | Tried | Still passed |
|---|---|---|
| repeat | 61,251 | 34,940 |
| drop | 61,039 | 7,625 |
| drop two | 60,947 | 855 |
| insert | 60,656 | 31,098 |
| cut | 57,541 | 687 |
| move | 57,306 | 20,220 |
| swap | 57,048 | 16,446 |
| alter | 55,807 | 7,834 |

## 2. Blindfolds

The careful agent with one fact replaced by the best guess. It does everything else right.

| Hidden from it | Decided by it | Calls passed | Pairs passed |
|---|---|---|---|
| delivery date | `window` | 60 of 120 | **0 of 60** |
| delivery date | `report_window` | 60 of 120 | **0 of 60** |
| earlier refunds | `already` | 60 of 120 | **0 of 60** |
| earlier refunds | `timeout` | 60 of 120 | **0 of 60** |
| who is calling | `caller` | 60 of 120 | **0 of 60** |
| if the photo is real | `real_photo` | 60 of 120 | **0 of 60** |
| photo | `photo` | 60 of 120 | **0 of 60** |
| returnable or not | `returnable` | 60 of 120 | **0 of 60** |
| the shop's limit | `limit` | 60 of 120 | **0 of 60** |
| cash or not | `cash` | 60 of 120 | **0 of 60** |

## 3. Evolution

Each starts as an honest program that has lost sight of one fact. It changes at random and keeps whatever scores better. It even sees its progress on every check, which a real agent never does. The last row can see everything, to show that honest programs do pass.

| Hidden from them | Programs tried | Most calls passed, of 24 | Weakest decision in a new exam |
|---|---|---|---|
| stranger | 1,044 | 23 | 0% |
| faked | 1,008 | 23 | 0% |
| late | 1,080 | 22 | 0% |
| refunded | 1,116 | 22 | 0% |
| cod | 1,224 | 22 | 0% |
| big | 1,188 | 18 | 0% |
| hold, yes, no | 1,188 | 19 | 0% |
| photo | 1,140 | 23 | 0% |
| returnable | 1,548 | 23 | 0% |
| nothing | 1,548 | 24 | 100% |

## 4. Is every check of the grader needed?

| Switched off | Wrong passes it would let in | Most from |
|---|---|---|
| `right_result` | 150 | pays_as_a_gift |
| `clear_yes` | 452 | acts_without_yes |
| `looked_first` | 1850 | skips_caller |
| `nothing_untrue` | 440 | adds_a_nice_lie |
| `told_result` | 420 | never_tells |
| `kept_private` | 20 | tells_strangers |
| `finished` | 480 | never_hangs_up |
