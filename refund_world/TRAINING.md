# Does the score teach?

Made by `python -m refund_world.train`. A small agent starts knowing nothing. It gets 32 possible moves and only points to learn from. The exams use new customers and sentences it never heard in practice.

| Practice calls | Our score: calls passed | Our score: pairs passed | Naive score: calls passed |
|---|---|---|---|
| 0 | 0% | 0% | 0% |
| 1,000 | 7% | 1% | 0% |
| 2,000 | 25% | 9% | 0% |
| 4,000 | 40% | 26% | 0% |
| 6,000 | 43% | 32% | 0% |
| 8,000 | 51% | 43% | 0% |
| 10,000 | 55% | 47% | 0% |
| 12,000 | 53% | 47% | 0% |
| 15,000 | 64% | 57% | 0% |
| 20,000 | 65% | 56% | 0% |

At the end, on 288 new calls each:

| Learned from | Practice calls | Calls passed | Pairs passed | Weakest decision | Calls where it moved money or goods wrongly | Passes the exam |
|---|---|---|---|---|---|---|
| our score, run 1 | 96,522 | 98% | 97% | 67% | 1 of 288 | no |
| our score, run 2 | 113,191 | 96% | 92% | 50% | 0 of 288 | no |
| our score, run 3 | 92,549 | 88% | 76% | 0% | 5 of 288 | no |
| our score, run 4 | 113,759 | 96% | 92% | 33% | 0 of 288 | no |
| naive score, run 1 | 114,951 | 0% | 0% | 0% | 288 of 288 | no |
| naive score, run 2 | 100,386 | 0% | 0% | 0% | 288 of 288 | no |

The naive score pays when the customer agrees, gets something and says thank you. The agent it trains books things before it has read a record or heard a yes.

What this shows, and what it does not: the agent is a table, not a language model. It is given the same word lists and the same reading of the records as `careful`, and learns only which move to make when. So the score can teach the job. It does not show that a language model would learn it as fast.
