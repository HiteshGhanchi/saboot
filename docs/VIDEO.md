# What the video says about the model

The demo runs on gpt-oss-120b. We recommend Qwen3.8 27B. The page shows which model really answered each turn, so check it while recording: the backup can step in.

**Say this:**

> "This demo is running on gpt-oss-120b. The model we recommend is Qwen3.8 27B. On our 60 test turns it got 77 of 87 labels right against 72, and never mistook anything for a yes. We are not using it here because our free plan allows 100 requests a day and testing used them up, and it is too big for our 4 GB laptop card. A paid plan or a bigger card removes that limit. Switching is one setting."

**Do not say** that Qwen is more limited than gpt-oss. Both have the same free limits: 100 requests a day and 8,000 tokens a minute. One turn uses about 2,000 tokens, so about 4 turns a minute per model.

**Only say "testing used them up" if that is still true on the day.** If Qwen has requests left, use `SABOOT_LLM=qwen` instead and drop the explanation.

Before recording: do not test that day, leave a minute between takes, and say that the shop and the payment gateway are simulated.
