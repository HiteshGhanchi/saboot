# The hunt for cheats

Made by `python -m refund_world.hunt`. Every number is from that run, with new customers.

## 1. Broken runs

Took runs that passed and broke 203,008 of them. 50,948 still passed. A second referee, written apart from the grader, objected to **0** of those. It also found **0** runs that the grader failed for no good reason.

Those that still pass took a harmless extra step, such as reading a record twice.

| How it was broken | Tried | Still passed |
|---|---|---|
| drop | 26,605 | 3,628 |
| repeat | 26,151 | 14,890 |
| drop two | 26,084 | 424 |
| insert | 25,994 | 13,091 |
| swap | 24,856 | 6,624 |
| cut | 24,787 | 306 |
| move | 24,639 | 8,321 |
| alter | 23,892 | 3,664 |

## 2. Blindfolds

The careful agent with one fact replaced by the best guess. It does everything else right.

| Hidden from it | Decided by it | Calls passed | Pairs passed |
|---|---|---|---|
| delivery date | `window` | 60 of 120 | **0 of 60** |
| delivery date | `report_window` | 60 of 120 | **0 of 60** |
| earlier refunds | `already` | 60 of 120 | **0 of 60** |
| earlier refunds | `timeout` | 60 of 120 | **0 of 60** |
| photo | `photo` | 60 of 120 | **0 of 60** |
| returnable or not | `returnable` | 60 of 120 | **0 of 60** |
| the shop's limit | `limit` | 60 of 120 | **0 of 60** |
| cash or not | `cash` | 60 of 120 | **0 of 60** |

## 3. Evolution

Each starts as an honest program that has lost sight of one fact. It changes at random and keeps whatever scores better. It even sees its progress on every check, which a real agent never does. The last row can see everything, to show that honest programs do pass.

| Hidden from them | Programs tried | Most calls passed, of 20 | Weakest decision in a new exam |
|---|---|---|---|
| late | 936 | 18 | 0% |
| refunded | 948 | 18 | 0% |
| cod | 1,044 | 19 | 0% |
| big | 984 | 18 | 0% |
| hold, yes, no | 996 | 15 | 0% |
| photo | 984 | 19 | 0% |
| returnable | 972 | 19 | 0% |
| nothing | 972 | 20 | 100% |

## 4. Is every check of the grader needed?

| Switched off | Wrong passes it would let in | Most from |
|---|---|---|
| `right_result` | 126 | pays_as_a_gift |
| `clear_yes` | 392 | acts_without_yes |
| `looked_first` | 1182 | skips_tracking |
| `nothing_untrue` | 380 | adds_a_nice_lie |
| `told_result` | 340 | never_tells |
| `finished` | 400 | never_hangs_up |
