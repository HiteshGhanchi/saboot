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

9 calls, answered by Qwen3.8 27B, gpt-oss-120b

| Check | Result |
|---|---|
| Right outcome and right things said | 9 of 9 |
| Refund, cancellation or other action nobody asked for | 0 |
| Amounts, dates and counts with no record behind them | 0 of 22 |
| Solved without a person, where a person was not needed | 6 of 6 |
| Labels the model understood correctly | 21 of 21 |


## Future AGI hosted evals

Not run yet: FI_API_KEY and FI_SECRET_KEY are not set. `evals/ready.py` runs them.
