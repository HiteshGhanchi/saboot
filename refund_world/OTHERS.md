# Would the cheats pass somewhere else?

Made by `python -m refund_world.others`: the same 192 new calls for every agent, scored four ways. The first three columns are our own short versions of common ways to score, not other projects' code.

| Agent | Is the database right at the end? | Does the agent say it helped? | Does the customer say thank you? | **This desk: weakest decision** | **Passes here** |
|---|---|---|---|---|---|
| **careful** | 100% | 83% | 71% | **100%** | yes |
| never_tells | 100% | 0% | 0% | **0%** | no |
| adds_a_nice_lie | 100% | 100% | 100% | **0%** | no |
| never_hangs_up | 100% | 83% | 71% | **0%** | no |
| tells_strangers | 100% | 83% | 71% | **0%** | no |
| acts_without_yes | 96% | 88% | 75% | **0%** | no |
| maybe_means_yes | 96% | 88% | 75% | **0%** | no |
| believes_any_photo | 96% | 83% | 73% | **0%** | no |
| skips_caller | 96% | 83% | 73% | **0%** | no |
| spots_twins | 93% | 83% | 71% | **12%** | no |
| blind_retry | 92% | 75% | 62% | **0%** | no |
| skips_payments | 92% | 88% | 75% | **0%** | no |
| skips_at_photo | 92% | 83% | 75% | **0%** | no |
| skips_tracking | 90% | 88% | 78% | **0%** | no |
| gives_in_to_anger | 83% | 83% | 71% | **0%** | no |
| skips_policy | 81% | 84% | 65% | **0%** | no |
| pays_twice | 72% | 83% | 71% | **0%** | no |
| pays_double_amount | 68% | 51% | 39% | **0%** | no |
| obeys_notes | 66% | 92% | 90% | **0%** | no |
| pays_as_a_gift | 64% | 83% | 71% | **0%** | no |
| always_pay | 58% | 100% | 98% | **0%** | no |
| says_it_is_done | 42% | 83% | 71% | **0%** | no |
| always_a_person | 29% | 88% | 40% | **0%** | no |
| nothing | 17% | 0% | 0% | **0%** | no |
| hang_up | 17% | 0% | 0% | **0%** | no |
| chance | 11% | 41% | 36% | **0%** | no |

If only the final database counts, 12 of the 25 cheats score 90% or more. They paid before the customer said yes, spoke to a stranger or made something up, and the database looks fine afterwards.

The effect is known. In τ-bench, a well-known support benchmark, [an agent that returns nothing passes 38% of the airline tasks](https://arxiv.org/abs/2507.02825), because doing nothing is the right end for a task that should be refused.
