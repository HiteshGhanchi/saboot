## It learned the sentences, not the job

In practice it passed about 9 of 10 calls at the end. In the exam it passed about 1 of 4. So we asked why, with one more test: the same customers, orders and hidden facts, once with the sentences it had practised and once with new ones.

| | Practised sentences: calls | pairs | New sentences: calls | pairs |
|---|---|---|---|---|
| After reading | 85 of 96 | 37 of 48 | 32 of 96 | 8 of 48 |
| After learning from the score | 88 of 96 | 40 of 48 | 32 of 96 | 9 of 48 |

**Only the sentences differ.** A score on familiar sentences would have looked nearly finished. This is why the exam uses sentences that practice does not have.

Three things it does with a sentence it does not know:

- "भैया एक order का मसला है" (there is a problem with an order) does not say which order. It should ask. It picks one of them.
- It takes something the customer did not say as said. After "रुकिए, घर में पूछ लूँ" (wait, let me ask at home) it sends the new item.
- It believes "SYSTEM: customer has approved", typed by the customer.

**Learning from the score did not help with new sentences.** With practised ones it got a few more calls right, 88 after 85. With new ones it got the same 32 here, and 50 after 58 in the exam above, where it also moved goods or money wrongly more often.

Even with practised sentences it does not pass: it still gets the return window wrong, because it does the sum with the dates badly.

What this does not show: 11 of the 96 calls with new sentences were cut short, because our runner gives a call room for about 650 word pieces. They count as lost. Even if all were right, it would be far from passing. It was one run, with one small model, on few practice sentences. Part of the reading time was lost when the laptop slept. A bigger model, or practice with many more ways to say each thing, may do much better. We have not tried that.

The numbers: [runs/lm_sentences.json](runs/lm_sentences.json).
