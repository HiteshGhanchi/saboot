# The hunt for cheats

Made by `python -m refund_world.hunt`. Every number is from that run, with new customers.

## 1. Broken runs

Took runs that passed and broke 907,273 of them. 231,566 still passed. A second referee, written apart from the grader, objected to **0** of those. It also found **0** runs that the grader failed for no good reason.

Those that still pass took a harmless extra step, such as reading a record twice.

| How it was broken | Tried | Still passed |
|---|---|---|
| drop two | 117,404 | 1,682 |
| repeat | 117,075 | 67,480 |
| drop | 117,025 | 14,812 |
| insert | 116,420 | 60,098 |
| cut | 110,644 | 1,349 |
| move | 110,583 | 38,933 |
| swap | 110,347 | 31,885 |
| alter | 107,775 | 15,327 |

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
| stranger | 1,368 | 23 | 0% |
| faked | 1,356 | 23 | 0% |
| late | 1,404 | 22 | 0% |
| refunded | 1,452 | 22 | 0% |
| cod | 3,468 | 22 | 0% |
| big | 3,600 | 23 | 0% |
| hold, yes, no | 3,588 | 19 | 0% |
| photo | 3,552 | 23 | 0% |
| returnable | 2,364 | 23 | 0% |
| nothing | 2,364 | 24 | 100% |

## 4. Is every check of the grader needed?

| Switched off | Wrong passes it would let in | Most from |
|---|---|---|
| `right_result` | 137 | pays_as_a_gift |
| `clear_yes` | 452 | acts_without_yes |
| `looked_first` | 1838 | skips_caller |
| `nothing_untrue` | 440 | adds_a_nice_lie |
| `told_result` | 420 | never_tells |
| `kept_private` | 20 | tells_strangers |
| `finished` | 480 | never_hangs_up |
