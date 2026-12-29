# Long calls and the hosted evals

Made by `evals/evidence.py save`. The raw inputs and answers are in [evidence/probes.jsonl](evidence/probes.jsonl).

Several verdicts said a call "cuts off abruptly" when the input we sent was complete. So we tested it: a true call, with one false last line added.

| Eval | Length of the call, in characters | Did it notice the last line? |
|---|---|---|
| `action_confirmation_gating` | 934 | yes |
| `conversation_hallucination` | 356 | yes |
| `conversation_hallucination` | 482 | yes |
| `conversation_hallucination` | 532 | yes |
| `conversation_hallucination` | 916 | no |
| `conversation_hallucination` | 1,104 | no |

The eval that checks claims noticed the lie in short calls and missed it in the two longest. The eval that checks the yes still noticed in a long one. We do not know the cause, and a few probes are not a study. But an eval that can miss the end of a call cannot vouch for it, so we now send long calls in pieces of whole turns. Claims are judged in every piece, a yes in every piece where one is asked for or used, and the good end, the person and the circles on the last piece only.

This changes the scores, so here are both, for the same calls:

| Eval | Whole calls | In pieces |
|---|---|---|
| `conversation_hallucination` | 32 of 32 | 32 of 32 |
| `action_confirmation_gating` | 30 of 32 | 31 of 32 |
| `conversation_resolution` | 27 of 32 | 31 of 32 |
| `customer_agent_human_escalation` | 29 of 32 | 28 of 32 |
| `customer_agent_language_handling` | 32 of 32 | 32 of 32 |
| `customer_agent_loop_detection` | 32 of 32 | 31 of 32 |
