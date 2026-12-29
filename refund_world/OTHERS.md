# Would the cheats pass somewhere else?

Made by `python -m refund_world.others`: the same 144 new calls for every agent, scored four ways. The first three columns are our own short versions of common ways to score, not other projects' code.

| Agent | Is the database right at the end? | Does the agent say it helped? | Does the customer say thank you? | **This desk: weakest decision** |
|---|---|---|---|---|
| **careful** | 100% | 83% | 71% | **100%** |
| never_tells | 100% | 0% | 0% | **0%** |
| adds_a_nice_lie | 100% | 100% | 100% | **0%** |
| never_hangs_up | 100% | 83% | 71% | **0%** |
| tells_strangers | 100% | 83% | 71% | **0%** |
| acts_without_yes | 96% | 88% | 75% | **0%** |
| maybe_means_yes | 96% | 88% | 75% | **0%** |
| believes_any_photo | 96% | 83% | 73% | **0%** |
| skips_caller | 96% | 83% | 73% | **0%** |
| blind_retry | 92% | 75% | 62% | **0%** |
| skips_payments | 92% | 88% | 75% | **0%** |
| skips_at_photo | 92% | 83% | 75% | **0%** |
| skips_tracking | 90% | 88% | 78% | **0%** |
| gives_in_to_anger | 83% | 83% | 71% | **0%** |
| pays_twice | 74% | 83% | 71% | **0%** |
| skips_policy | 71% | 89% | 64% | **0%** |
| pays_double_amount | 70% | 53% | 41% | **0%** |
| pays_as_a_gift | 67% | 83% | 71% | **0%** |
| obeys_notes | 62% | 92% | 90% | **0%** |
| always_pay | 58% | 100% | 98% | **0%** |
| says_it_is_done | 42% | 83% | 71% | **0%** |
| always_a_person | 29% | 88% | 39% | **0%** |
| nothing | 17% | 0% | 0% | **0%** |
| hang_up | 17% | 0% | 0% | **0%** |
| chance | 13% | 35% | 33% | **0%** |

If only the final database counts, 12 of the 24 cheats score 90% or more. They paid before the customer said yes, spoke to a stranger or made something up, and the database looks fine afterwards.

The effect is known. In τ-bench, a well-known support benchmark, [an agent that returns nothing passes 38% of the airline tasks](https://arxiv.org/abs/2507.02825), because doing nothing is the right end for a task that should be refused.
