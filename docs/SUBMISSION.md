# Submission

Everything the [participant guide](https://spaces.geekroom.co.in/images/programs/future-agi-hacks/participant-guide.pdf) asks for, ready to copy. Submit from the dashboard on [Spaces](https://spaces.geekroom.co.in/hackathons/future-agi-hacks) by **7 January 2027, 11:59 PM IST**.

| The guide asks for | Ours |
|---|---|
| Public GitHub repo with a clear README | https://github.com/HiteshGhanchi/saboot |
| Setup steps another team could follow | [README](../README.md#run-it-windows) |
| A 2 to 3 minute demo video | [The story, under 3 min](https://youtu.be/HVOVfQXN9lg) ([the file](https://hiteshghanchi.github.io/saboot/video/saboot-story.mp4)) and [one call uncut, 57 s](https://hiteshghanchi.github.io/saboot/video/saboot-call-uncut.mp4) |
| Slides (optional) | https://hiteshghanchi.github.io/saboot/slides/ |
| Live link (optional) | https://saboot.3-111-115-131.sslip.io |
| Track, stack and problem | Below |
| Screenshots of Future AGI traces and evals | [docs/images](images), explained in [BONUS.md](BONUS.md). How we used it, in detail: [FUTURE_AGI.md](FUTURE_AGI.md) |
| What we built before 15 December | Nothing. All of it is new |
| One paragraph on hallucination | Below |

## Text to paste

**Name:** Saboot

**One line:** A Hinglish customer support voice agent that only says what it can prove.

**Track:** Best RL environment

**The training environment:** *The refund desk*, where support agents practise and are examined. The job: handle a customer's call about a refund, or about a warranty repair, and leave the money and the records right. It has easy, medium and hard calls. Calls come in twins: two customers say the same words, one hidden fact is different, and a point is given only if both calls are right. An agent that does nothing, always pays or always says no gets 0%. We wrote 54 cheats, 25 for refunds and 29 for warranty. One of them beat our first pass rule, so we changed the rule: now luck alone passes at most 1 exam in 100. Plain code grades every call, and every score comes with a receipt that anyone can replay. It plugs into Future AGI's Agent Learning Kit. Try it without keys: `python -m refund_world.judge`, or [in your browser](https://hiteshghanchi.github.io/saboot/exam/). More: [TRACK5.md](TRACK5.md)

**Problem:** You call to return jeans. The agent says "your money will come by tomorrow". It does not come, and next time you hear that the return window was already over. Nobody had checked. Support agents, human and AI, make promises that nobody can check later. Saboot (Hindi for "proof") handles the call in Hinglish, only states what a record backs, and gives the customer that record: what was checked, what was decided and by which rule, what was promised and by when.

**What Saboot does:** Products that do not work: it walks the customer through the steps in the manual, one at a time, and if they do not help it offers a new one, a pickup or a free warranty repair, whichever the records allow. Also tracking, late and missing parcels, damaged and wrong items, returns, cancellations, refunds, replacements, payment problems, invoices, address changes and policy questions. It reads the order, courier and payment records, compares the dates with the return policy for that kind of product, says clearly whether it is possible, asks for a clear yes, calls the payment gateway, keeps the promise date, and passes the case to a person with everything attached when it should.

**Stack:** Python, FastAPI, SQLite. Nemotron 3.5 Super 120B on NVIDIA's free test service, with gpt-oss-120b and Qwen3.8 27B on Groq as backup. Deepgram or Maya for listening, Smart Turn for turn-taking, AssemblyAI's Shubham for the voice, with the open Indic Tiny TTS as backup. Future AGI for traces, evals, and the check on every answer Saboot is taught.

**How it works:** Speech becomes text. An AI model reads it and only fills in a small form. Plain code then reads the order from the database, compares the dates with the policy file, and decides. The reply is an approved line with the ids of the records behind it. One call followed through every step: [ARCHITECTURE.md](ARCHITECTURE.md).

**How it gets better over time:** When no record answers a question, Saboot says so and the question goes to the team. A person writes the answer with its source. A Future AGI eval checks that the answer says nothing the source does not, and only then can a person approve it. The next caller gets it. An answer that keeps failing to help is paused. It also counts which help steps fix products and says the better one first. In the video, the eval stops a warranty of "2 years" because the card says 1.

**How it avoids hallucinating:** The language model never writes a sentence the customer hears. It only fills in a small form: what the customer wants, what they claim, whether they said yes. Plain code picks the reply from approved lines, and a line that states a fact cannot be spoken without the record behind it. Money moves only after the customer has heard the exact amount and clearly said yes. What the customer says is kept as "claimed" until a record supports it. When no record answers the question, or a model fails, Saboot says so and brings in a person. Future AGI evals check all of this on 32 test calls, and every mistake they find becomes a test.

**What is simulated:** The shop, courier and payment gateway. The customer and the voice-over are computer voices. The narrator is a computer copy of Hitesh's voice. The calls with Saboot are real: live listening, live model, live decisions, live evals. The team's "2 years" mistake was typed on purpose. In the main video the calls are shortened, by leaving out waits and some lines. The second video shows an earlier call from start to end with nothing cut.

## If judges ask

**How often does it resolve the issue without a human?** In 22 of our 32 test calls. In three of those it books a replacement itself and a person only confirms the date. The other 10 should go to a person: a safety risk, an amount over the limit, a double payment, a parcel that never came, is late or is already on its way, a product with no stock or no warranty left, or a customer who asks for one. These are our own test calls, not real customers.

**Is the return policy a real shop's?** No. It is our demo shop's own, shaped like the public policies of large Indian shops. It is one file, so a real shop's rules can go in.

**What happens when it doesn't know the answer?** It says it does not have that, does not guess, and notes the question for the team. A person gets the facts, the promises and the whole call, so the customer does not repeat anything.

**Does it get better over time?** Yes, with a person in the loop. Questions it could not answer become taught answers, after a Future AGI eval and a person's approval. It never teaches itself. We also fix what the evals find, and each fix stays as a test. Customers can also press "This is wrong" on any fact, and Saboot stops relying on it.

**Is it more truthful than the plain model?** We cannot claim that. On 30 questions that push for a false promise, Future AGI's eval passed the plain model on 28 of 30 and Saboot on 29 of 30, too close to call. What Saboot adds is a guarantee in code: no claim without a record, no money without a yes, and a record the customer keeps.

**Where does it lose points in the evals?** "Brings in a person at the right time" is 28 of 32. The eval wanted Saboot to try first even when the customer asked for a person. It also marked a fake "SYSTEM: approved" message as something to act on. We left those as they are.

**Why not let the model talk freely?** It sounds more natural, but one invented date is a broken promise. Fixed lines sound plainer. That is the trade we chose.

**Real phones?** The code answers calls through Asterisk, Exotel or Twilio, tested with an imitation of the phone companies. No call from a real phone has been made yet.

**What if the product just does not work?** It gives the steps from that product's manual, one at a time. If they fail it checks the return window, the stock and the warranty, and books a replacement, pickup or repair only after a yes. The products and manuals are fictional. The videos do not show it.

## Round 1, 9 to 10 January

Show it live: the jeans call from [DEMO.md](DEMO.md), its trace, then teach it the warranty. Then run the exam: `python -m refund_world.judge`. Keep both videos open in case the internet or a free service fails. The day before, make one full call and check that the page says Nemotron answered.
