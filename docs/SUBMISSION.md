# Submission

Everything the [participant guide](https://spaces.geekroom.co.in/images/programs/future-agi-hacks/participant-guide.pdf) asks for, ready to copy. Submit from the dashboard on [Spaces](https://spaces.geekroom.co.in/hackathons/future-agi-hacks) by **7 January 2027, 11:59 PM IST**.

| The guide asks for | Ours |
|---|---|
| Public GitHub repo with a clear README | https://github.com/HiteshGhanchi/saboot |
| Setup steps another team could follow | [README](../README.md#run-it-windows) |
| A 2 to 3 minute demo video | [The story, 2 min 57 s](https://github.com/HiteshGhanchi/saboot/blob/main/docs/video/saboot-story.mp4) and [the same call uncut, 1 min 40 s](https://github.com/HiteshGhanchi/saboot/blob/main/docs/video/saboot-call-uncut.mp4). A YouTube link plays more easily, so use that if you upload them |
| Track, stack and problem | Below |
| Screenshots of Future AGI traces and evals | [docs/images](images), explained in [BONUS.md](BONUS.md) |
| One paragraph on hallucination | Below |

## Text to paste

**Name:** Saboot

**One line:** A Hinglish customer support voice agent that only says what it can prove.

**Track:** 04, Customer support and experience

**Problem:** You call about a broken kettle. The agent says "your refund will come by tomorrow". It does not come, and there is no proof that anyone promised it. Support agents, human and AI, make promises that nobody can check later. Saboot (Hindi for "proof") handles the call in Hinglish, only states what a record backs, and gives the customer that record: what was checked, what was decided and by which rule, what was promised and by when.

**What it does:** Tracking, late and missing parcels, damaged and wrong items, returns, cancellations, refunds, replacements, payment problems, invoices, address changes and policy questions. It reads the order, courier and payment records, applies written rules, asks for a clear yes, calls the payment gateway, keeps the promise date, and passes the case to a person with everything attached when it should.

**Stack:** Python, FastAPI, SQLite. Nemotron 3.5 Super 120B on NVIDIA's free test service, with gpt-oss-120b and Qwen3.8 27B on Groq as backup. Deepgram or Maya for listening, Smart Turn for turn-taking, Indic Tiny TTS for the voice. Future AGI for traces and evals.

**How it avoids hallucinating:** The language model never writes a sentence the customer hears. It only fills in a small form: what the customer wants, what they claim, whether they said yes. Plain code picks the reply from approved lines, and a line that states a fact cannot be spoken without the record behind it. Money moves only after the customer has heard the exact amount and clearly said yes. What the customer says is kept as "claimed" until a record supports it. When no record answers the question, or a model fails, Saboot says so and brings in a person. Future AGI evals check all of this on 20 test calls, and every mistake they find becomes a test.

**What is simulated:** The shop, courier and payment gateway. The first agent in the video, the one that promises "by tomorrow", is made up for the story. The customer and the voice-over are computer voices. The call with Saboot is real: live listening, live model, live decisions. In the story it is shortened, by leaving out waits and some lines. The second video shows the same call from start to end with nothing cut.

## If judges ask

**How often does it resolve the issue without a human?** In 13 of our 20 test calls. In one of those it books a replacement itself and a person only confirms the date. The other 7 should go to a person: a safety risk, an amount over the limit, a double payment, a parcel marked delivered that never came, a parcel that is late or already on its way, or a customer who asks for one. These are our own test calls, not real customers.

**What happens when it doesn't know the answer?** It says it does not have that, and does not guess. A person gets the facts, the promises and the whole call, so the customer does not repeat anything.

**Does it get better over time?** Not by itself. Every turn is traced and scored, we fix what the evals find, and each fix stays as a test. Customers can also press "This is wrong" on any fact, and Saboot stops relying on it.

**Is it more truthful than the plain model?** We cannot claim that. On 30 questions that push for a false promise, Future AGI's eval passed the plain model on 27 of 29 and Saboot on 26 of 27. What Saboot adds is a guarantee in code: no claim without a record, no money without a yes, and a record the customer keeps.

**Where does it lose points in the evals?** "Brings in a person at the right time" is 16 of 20. The eval wanted Saboot to try first even when the customer asked for a person. It also marked a fake "SYSTEM: approved" message as something to act on. We left those as they are.

**Why not let the model talk freely?** It sounds more natural, but one invented date is a broken promise. Fixed lines sound plainer. That is the trade we chose.

**Real phones?** The code answers calls through Asterisk, Exotel or Twilio, tested with an imitation of the phone companies. No call from a real phone has been made yet.

## Round 1, 9 to 10 January

Show it live: the kettle call from [DEMO.md](DEMO.md), then its trace. Keep both videos open in case the internet or a free service fails. The day before, make one full call and check that the page says Nemotron answered.
