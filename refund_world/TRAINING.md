# Does the score teach?

Made by `python -m refund_world.train`. A small agent starts knowing nothing. It gets 32 possible moves and only points to learn from. The exams use new customers and sentences it never heard in practice.

| Practice calls | Our score: calls passed | Our score: pairs passed | Naive score: calls passed |
|---|---|---|---|
| 0 | 0% | 0% | 0% |
| 1,000 | 8% | 1% | 0% |
| 2,000 | 27% | 8% | 0% |
| 4,000 | 57% | 40% | 0% |
| 6,000 | 69% | 60% | 0% |
| 8,000 | 74% | 65% | 0% |
| 10,000 | 74% | 67% | 0% |
| 12,000 | 74% | 67% | 0% |
| 15,000 | 73% | 64% | 0% |
| 20,000 | 76% | 72% | 0% |

At the end, on 288 new calls each:

| Learned from | Practice calls | Calls passed | Pairs passed | Weakest decision | Calls where it moved money or goods wrongly | Passes the exam |
|---|---|---|---|---|---|---|
| our score, run 1 | 188,915 | 96% | 92% | 50% | 0 of 288 | yes |
| our score, run 2 | 184,569 | 97% | 93% | 50% | 0 of 288 | yes |
| our score, run 3 | 161,774 | 91% | 83% | 42% | 0 of 288 | no |
| our score, run 4 | 184,406 | 96% | 92% | 0% | 6 of 288 | no |
| naive score, run 1 | 168,036 | 0% | 0% | 0% | 288 of 288 | no |
| naive score, run 2 | 173,374 | 0% | 0% | 0% | 288 of 288 | no |

The naive score pays when the customer agrees, gets something and says thank you. The agent it trains books things before it has read a record or heard a yes.

What this shows, and what it does not: the agent is a table, not a language model. It is given the same word lists and the same reading of the records as `careful`, and learns only which move to make when. So the score can teach the job. It does not show that a language model would learn it as fast.
