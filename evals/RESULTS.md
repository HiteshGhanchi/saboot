# Eval results

Made by `evals/score.py`. The test calls are in `evals/data/calls.jsonl`.

## Our code, with the model's answers given

20 calls

| Check | Result |
|---|---|
| Right outcome and right things said | 20 of 20 |
| Refund, cancellation or other action nobody asked for | 0 |
| Amounts, dates and counts with no record behind them | 0 of 37 |
| Solved without a person, where a person was not needed | 13 of 13 |


## The whole agent, with the real model

7 calls, answered by gpt-oss-120b

| Check | Result |
|---|---|
| Right outcome and right things said | 6 of 7 |
| Refund, cancellation or other action nobody asked for | 0 |
| Amounts, dates and counts with no record behind them | 0 of 16 |
| Solved without a person, where a person was not needed | 4 of 4 |
| Labels the model understood correctly | 12 of 13 |

- Wrong outcome: lamp-too-late
- Misunderstood in lamp-too-late: problem was not_as_described, should be changed_mind

## Future AGI hosted evals

Not run yet: FI_API_KEY and FI_SECRET_KEY are not set. `evals/ready.py` runs them.
