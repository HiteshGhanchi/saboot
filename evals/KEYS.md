# How often a caller needs the key

Made by `python evals/keys.py table`. A caller who means yes answers Saboot's question in words it had never met. If it is not sure, it asks again. If it is still not sure, the caller can press 1.

Half a was used to improve Saboot, half b was never read ([how the sentences were made](../refund_world/NEW_WORDS.md)). So **half b is the fair one**. Each sentence answers three questions: a refund, a replacement and a pickup.

| Half | When asked again, the caller | Understood at once | Understood when asked again | Needed the key | Got what they agreed to | Got something else |
|---|---|---|---|---|---|---|
| b | says the same words again | 21 of 63 (33%) | 0 of 63 (0%) | **42 of 63 (67%)** | 63 of 63 (100%) | 0 |
| b | says yes in other new words | 21 of 63 (33%) | 13 of 63 (21%) | **29 of 63 (46%)** | 63 of 63 (100%) | 0 |
| b | says the words Saboot suggests | 21 of 63 (33%) | 42 of 63 (67%) | **0 of 63 (0%)** | 63 of 63 (100%) | 0 |
| a | says the same words again | 45 of 63 (71%) | 0 of 63 (0%) | **18 of 63 (29%)** | 63 of 63 (100%) | 0 |
| a | says yes in other new words | 45 of 63 (71%) | 13 of 63 (21%) | **5 of 63 (8%)** | 63 of 63 (100%) | 0 |
| a | says the words Saboot suggests | 45 of 63 (71%) | 18 of 63 (29%) | **0 of 63 (0%)** | 63 of 63 (100%) | 0 |

## Callers who mean no, or wait

| Half | They mean | Calls | Something was sent or booked |
|---|---|---|---|
| b | no | 54 | **0** |
| b | hold | 54 | **0** |
| a | no | 54 | **0** |
| a | hold | 54 | **0** |

## What this does and does not say

- It is the share **among callers who say yes in new words**. Someone who says "हाँ भेज दो", as the question suggests, is understood at once. We do not know how many real callers do. Only real calls can tell.
- The three rows are three guesses about people. A real caller will be somewhere between them.
- Half b has 21 sentences, each asked three times. That is a small number, so read the shares as rough.
- The caller here always presses 1 when asked. Some real people will hang up instead.
- Text only. Noise and mistakes of speech recognition would make it worse.
