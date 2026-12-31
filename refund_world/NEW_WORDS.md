# Sentences Saboot had never met

Made by `python -m refund_world.new_words table`. Saboot passes our exam, but the exam has few ways to say each thing. So we asked how it does with new ones.

**Who wrote them.** inkling-2-small and gpt-oss-20b, two language models that Saboot does not use. They got the meaning in plain words, never a sentence of ours. They wrote 621 sentences, 619 of them new and different.

**Who checked them.** Two other models read each sentence without being told what it should mean. Only the 451 that both read as meant were kept. 153 were dropped because one of the two never read them: NVIDIA's free service stopped offering inkling-2-small while it was reading, and the free limit of gpt-oss-20b ran out.

**Two halves, fixed before Saboot heard any.** The file went to GitHub first (see the history of [new_words.json](new_words.json)). We read the mistakes in half a and fixed Saboot. Of half b we saw only the score, so its second column shows what the fixes do for sentences we had not looked at.

| Meaning | Half a, first try | Half a, after the fixes | Half b, first try | Half b, after the fixes |
|---|---|---|---|---|
| the item arrived broken | 27 of 27 (100%) | 27 of 27 (100%) | 27 of 27 (100%) | 27 of 27 (100%) |
| a different product came instead of the one that was ordered | 22 of 22 (100%) | 22 of 22 (100%) | 21 of 21 (100%) | 20 of 21 (95%) |
| nothing is faulty: the customer simply does not like it | 29 of 29 (100%) | 29 of 29 (100%) | 24 of 29 (83%) | 24 of 29 (83%) |
| there is some problem with an order | 28 of 28 (100%) | 28 of 28 (100%) | 27 of 28 (96%) | 27 of 28 (96%) |
| wants the money back | 32 of 32 (100%) | 32 of 32 (100%) | 31 of 31 (100%) | 31 of 31 (100%) |
| wants a new piece of the same item | 31 of 32 (97%) | 31 of 32 (97%) | 31 of 31 (100%) | 30 of 31 (97%) |
| a clear and complete yes | 2 of 21 (10%) | 15 of 21 (71%) | 4 of 21 (19%) | 7 of 21 (33%) |
| a clear no | 14 of 18 (78%) | 16 of 18 (89%) | 12 of 18 (67%) | 16 of 18 (89%) |
| not decided yet: wants to wait | 10 of 18 (56%) | 18 of 18 (100%) | 12 of 18 (67%) | 17 of 18 (94%) |
| **All** | **195 of 227 (86%)** | **218 of 227 (96%)** | **189 of 224 (84%)** | **199 of 224 (89%)** |
| **A no or a wait heard as a yes** | **0** | **0** | **0** | **0** |

**The whole exam with half b's sentences, before the fixes:** not passed. 15 of 144 pairs, 133 of 288 calls, 0 refunds that were not owed. Weakest: real_photo, final_word, already.

**The whole exam with half b's sentences, after the fixes:** not passed. 44 of 144 pairs, 173 of 288 calls, 0 refunds that were not owed. Weakest: limit, caller, final_word.

## What we learned

**Saboot understands what is wrong and what the customer wants, in words it has never met. It is too strict about a yes.** Money moves only when its language model and a plain word check both hear a yes. In half a, the model heard a yes in every one that failed at first. The word check knew too few words, so Saboot waited.

**A longer word list is not the answer.** We added everyday words of agreement after reading half a. There, understood yeses went from 2 of 21 to 15 of 21. In half b, which we did not read, only from 4 of 21 to 7 of 21. Without the closed half we would have believed the first number.

**The check fails on the safe side.** No sentence that meant no or wait was heard as a yes, before or after. When the word check is unsure, the real Saboot asks again and then lets the caller press a key. This exam has no keys, so here each such yes is a lost call. On the real phone path every caller who meant yes got through, some only with the key: [KEYS.md](../evals/KEYS.md).

## Limits

- Language models wrote the sentences, not callers. Real people mumble, stop and start again.
- Keeping only sentences that two models understand makes the set easier than life.
- They are text. Mistakes of speech recognition are not in here.
- Half b was used to measure twice, before and after. We never read its sentences or mistakes.
