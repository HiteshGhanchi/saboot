# Does the score teach?

Made by `python -m refund_world.train`. A small agent starts knowing nothing. It gets 29 possible moves and only points to learn from. The exams use new customers and sentences it never heard in practice.

| Practice calls | Our score: calls passed | Our score: pairs passed | Naive score: calls passed |
|---|---|---|---|
| 0 | 0% | 0% | 0% |
| 1,000 | 10% | 0% | 0% |
| 2,000 | 19% | 4% | 0% |
| 4,000 | 45% | 29% | 0% |
| 6,000 | 48% | 32% | 0% |
| 8,000 | 51% | 42% | 0% |
| 10,000 | 59% | 51% | 0% |
| 12,000 | 62% | 55% | 0% |
| 15,000 | 65% | 57% | 0% |
| 20,000 | 70% | 62% | 0% |

At the end, on 240 new calls each:

| Learned from | Practice calls | Calls passed | Pairs passed | Weakest decision | Calls where it moved money or goods wrongly | Passes the exam |
|---|---|---|---|---|---|---|
| our score, run 1 | 91,002 | 100% | 100% | 100% | 0 of 240 | yes |
| our score, run 2 | 81,208 | 68% | 65% | 33% | 9 of 240 | no |
| our score, run 3 | 89,545 | 95% | 89% | 33% | 0 of 240 | no |
| our score, run 4 | 83,670 | 96% | 92% | 50% | 0 of 240 | yes |
| naive score, run 1 | 74,223 | 0% | 0% | 0% | 240 of 240 | no |
| naive score, run 2 | 85,809 | 0% | 0% | 0% | 240 of 240 | no |

The naive score pays when the customer agrees, gets something and says thank you. The agent it trains books things before it has read a record or heard a yes.

What this shows, and what it does not: the agent is a table, not a language model. It is given the same word lists and the same reading of the records as `careful`, and learns only which move to make when. So the score can teach the job. It does not show that a language model would learn it as fast.
