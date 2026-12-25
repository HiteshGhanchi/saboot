# Saboot: build plan

_Saboot (सबूत) means "proof". Working name, not trademark-checked. Version 2, 25 Dec 2026. Version 1 was changed after the tests in [EDGE_CASES.md](EDGE_CASES.md). The detailed design is in [ARCHITECTURE.md](ARCHITECTURE.md)._

**One line:** a Hinglish voice agent for refunds and delivery problems that never says what it cannot prove, and follows up on every promise before the customer has to.

**Event:** Future AGI Hacks, Track 4 (Customer support and experience). Register by 31 Dec, submit by 7 Jan 11:59 PM IST, Round 1 on 9–10 Jan, final on 16 Jan.

---

## 1. The idea

Voice agents fail in a specific way: they sound certain while being wrong. "Your refund of ₹1,499 will arrive tomorrow" is a promise the company may have to honour. In *Moffatt v. Air Canada* (2024) a tribunal held the airline liable for a refund policy its chatbot invented.

Most products answer this with a better prompt. Saboot answers it with structure:

1. **The model never decides.** It works out what the customer wants. A deterministic policy engine decides whether a refund is allowed, and names the clause.
2. **The model never writes what the customer hears.** It chooses a speech act, such as "answer this question" or "offer these options". Code writes the sentence from an evidence ledger. No evidence, no sentence.
3. **Every promise is kept or escalated.** A promise has a due date. Saboot checks it and contacts the customer first if it will be late.
4. **Every call leaves a receipt for the customer.** Each line links to the record, policy rule or action behind it.

### What comes from Ghost

Ghost is our earlier desktop assistant. It listens to both sides of a call, detects when a question needs an answer, and shows an answer drawn only from supplied files. It never speaks. That gives Saboot its second idea, the **autonomy ladder**:

| Mode | What the AI does | Who talks to the customer |
|---|---|---|
| **Ghost** | Listens silently, records what it *would* have said and done, compares with the human | Human |
| **Whisper** | Shows proven answers and the allowed action on the human's screen | Human |
| **Autopilot** | Handles the call itself, for approved intents only | Saboot |

An intent (say, "return within 7 days") moves up only when its measured record is good enough, and moves down automatically when it slips. When Autopilot hands a call over, it drops to Whisper and keeps helping the human.

Shadow testing is already common advice in this industry, so we should not claim to have invented it. What we have not seen offered together is per-intent promotion backed by statistics, speech built only from evidence, kept promises, and a receipt the customer owns.

### How this answers the judges

| Criterion (25% each) | Our answer |
|---|---|
| Real problem, real value | Refunds for Indian online shoppers. The team has lived the customer side; we also talk to sellers, who would pay for it |
| Works live | A real browser call to a real database, with a visible claims panel. No scripted audio |
| Doesn't hallucinate | Speech acts built from evidence, a policy engine, and a measured comparison with the same model speaking freely |
| Agent design | Tools, memory across calls, follow-up on promises, human approval above a limit, handover with context |
| Bonus (+10) | Tracing from day one, evals on a test set, and one documented bug found through a trace |

Track 4 judges will also ask two direct questions. *How often does it resolve without a human?* We report the rate per intent from the test suite. *What happens when it doesn't know?* It says so and hands over, with the case already written up.

---

## 2. The moment that explains the product

The full case, with every database row, is in [ARCHITECTURE.md](ARCHITECTURE.md#3-one-case-from-start-to-finish). It is also the first automated test. The key moment:

| | |
|---|---|
| **Situation** | A ₹1,499 kettle arrived broken. The refund was sent on 5 January. The gateway takes 5–7 working days |
| **Customer** | *"Kal tak aa jayega na?"* |
| **Ordinary agent** | *"Ji haan, bilkul."* |
| **Saboot** | *"Nahi, kal tak nahi. Bank ko 5 se 7 working days lagte hain, yaani 14 January tak. Main 12 January ko khud check karungi."* |
| **12 January** | It checks, and sends the bank reference without being asked |

---

## 3. Architecture

```mermaid
flowchart LR
  C[Customer: browser or phone] <-->|WebRTC / SIP| LK[LiveKit server]
  LK <--> W[Agent worker]
  subgraph W[Agent worker, CPU]
    VAD[VAD + turn detector] --> ORCH[Dialogue controller]
    ORCH --> GATE[Phrase renderer]
  end
  W -->|audio| STT[Speech-to-text, GPU]
  STT -->|text| W
  ORCH <-->|OpenAI-compatible API| LLM[Open-weight LLM]
  GATE -->|text built from evidence| TTS[Text-to-speech, GPU]
  TTS --> LK
  ORCH <--> TOOLS[Tools API]
  TOOLS <--> POL[Policy engine]
  TOOLS <--> DB[(Postgres: orders, facts, decisions, actions)]
  GATE <--> DB
  W -->|OpenTelemetry| FAGI[Future AGI traces and evals]
  W --> CON[Console: live claims, Whisper, readiness]
  H[Human agent] <--> LK
  H <--> CON
```

### Components and choices

| Layer | Choice | Licence | Why | Fallback |
|---|---|---|---|---|
| Media | LiveKit server, LiveKit SIP | Apache-2.0 | Self-hosted, handles browser now and phone later, Future AGI's simulator joins LiveKit rooms directly | – |
| Agent framework | LiveKit Agents 1.9 (Python) | Apache-2.0 | `llm_node` and `tts_node` can be overridden, so our controller decides what is spoken. Preemptive generation is built in | Pipecat (BSD-2) |
| Turn-taking | Silero VAD + LiveKit turn detector `v1-mini` | LiveKit model licence, only inside LiveKit Agents | Runs on CPU, supports Hindi | Smart Turn v3.2 (BSD-2) |
| Speech-to-text | **Maya Transcribe** through llama.cpp | Apache-2.0 | Best open model on our clips: 108 of 116 meanings kept, 0.26 s a turn. See [model tests](MODEL_TESTS.md) | Deepgram Flux (111 of 116). It is also the second listener for one-word replies |
| LLM | **Qwen3.8 27B**, hosted, behind one OpenAI-compatible client | Apache-2.0 | 77 of 87 labels, no wrong yes, 0.37 s. Swap host or model without code changes. **Not on the laptop:** 2B is not accurate enough and 4B does not fit | gpt-oss-120b (72 of 87) |
| Text-to-speech | **Indic Tiny TTS** on the processor | CC-BY-4.0, credit required | 0.22 s a line against 1.9 s for Kokoro, and understood as well. How human it sounds is not judged yet | Svara-TTS on a cloud GPU (not tested), or a hosted API |
| Policy, speech acts, promises | Our own Python, FastAPI, Pydantic | – | This is the part worth owning | – |
| Data | Postgres. Redis only when LiveKit runs on more than one node | PostgreSQL | One database for facts, actions and the outbox | – |
| Console | Svelte 5 + TypeScript | MIT | Same UI stack as Ghost | – |
| Observability | traceAI-livekit, Agent Learning Kit | Apache-2.0 | Required by the event FAQ | – |

**Things checked that affect the build**

- **Free LLM tiers are too small for voice.** Groq's free plan allows 100 requests a day and 8,000 tokens a minute for gpt-oss-120b, and our prompt fits about 7 turns a minute. A single call uses about 8. We need a small paid balance: at the $0.33 / $0.71 per million tokens listed for gpt-oss-120b (the Qwen3.8 27B price is not checked yet), a 3-minute call costs about one US cent.
- **Kokoro was dropped.** It needs 1.9 s a line on an idle laptop processor.
- **Nemotron and Srota were dropped.** Nemotron turned "paisa mil gaya" into "nahi gaya". Srota invented amounts.
- **The guide's `ai-evaluation` package was replaced by `agent-learning-kit` on 12 December 2026**, and older `fi` packages overlap. Use one pinned environment for the agent and another for evals.
- **The event page says using Future AGI is required, while the guide calls it a bonus.** Treat it as required.

---

## 4. Why the claim gate was replaced

Version 1 let the model write sentences and blocked the ones containing unproven numbers, dates or phrases. In our own attack test, **23 of 24 false or misleading lines got through and 4 of 10 harmless ones were blocked**. The lines were chosen to be difficult, so this shows a hole rather than a typical rate. "Ji haan, bilkul" is a false promise with nothing in it to detect.

Version 2 uses a fixed set of about 20 speech acts with approved phrases. This removes invented sentences. It leaves two risks: choosing the **wrong act**, and sounding like a phone menu. Both are measured below.

---

## 5. Decisions, money and identity

Details are in [ARCHITECTURE.md](ARCHITECTURE.md). What changed from version 1:

- **A legal floor** sits above the shop's policy. Damaged, wrong, missing or late items are never refused automatically.
- **Every option must be offered** and heard before consent.
- **Refund stages are spoken exactly.** "Processed" does not mean the money has arrived.
- **No OTP on calls.** The call starts from the customer's signed-in order page, with a tap for larger amounts.
- **Cash on delivery** refunds go through a payout link, because there is no original payment method.
- **A courier's record is a report, not a fact.** If the customer disagrees, both are recorded.

---

## 6. Handover, Whisper and learning

**When to hand over:** the customer asks for a person, the same thing misunderstood twice, strong frustration, a decision that needs approval, or a legal or safety topic. A direct request for a human is honoured immediately, with no persuasion.

**What the human receives:** a three-line summary, facts proven so far, what was promised, what was tried, and the suggested next step with its clause. The AI then stays on as Whisper.

**Learning from outcomes.** An answer counts as working only if the outcome is confirmed: the money arrived or the replacement was delivered. Silence does not count, because the customer may have given up. From those cases:

1. Group calls where the human succeeded and the AI would have done something different.
2. Draft a new phrase or rule, with links to the calls behind it.
3. Run the whole regression suite against the draft.
4. A person approves it, and it ships as a new version that can be rolled back.

Nothing changes itself in production. For the hackathon, outcomes are seeded data and must be labelled as such.

**Promotion rule.** An intent reaches Autopilot when the *lower* end of the 95% confidence interval for agreement clears the bar, and there are no critical errors. Example: 190 correct out of 200 looks like 95%, but the interval's lower end is 91%. With a 90% bar it passes. With a 93% bar it stays in Whisper until there is more evidence.

---

## 7. Speed

Ghost measured 2.5–2.8 s from the end of a question to the first word. That is fine for reading and too slow for conversation. Targets, from the customer's last word to first sound:

| Step | Target | How |
|---|---|---|
| Decide they have finished | 300 ms | Local turn detector |
| Final transcript | 100 ms | Streaming, not batch |
| Model returns a move | 300 ms | Preemptive generation, stable prompt prefix, about 80 tokens |
| Checks and phrase | 15 ms | Plain code |
| First audio | 130 ms | Streaming speech, cached acknowledgements |
| Network | 80 ms | Same region |
| **Total** | **about 0.9 s median, 1.8 s at p95** | Phone calls will be slower |

Lessons carried over from Ghost:

- Ghost used a separate model call to decide whether to answer (0.8 s in the bench, 2.0 s live). Saboot drops it, because on a support call the agent is always being addressed.
- Keep connections warm. Ghost's first request was about four times slower than later ones.
- Do not discard earlier turns when a new one arrives quickly. That bug lost questions in Ghost.
- Load the order before the greeting finishes.

---

## 8. Evaluation

Tracing goes in with the first commit. The guide advises it, and the bonus needs a real "a trace showed us this was wrong" story.

**Test sets**

| Set | Size | Purpose |
|---|---|---|
| Policy combinations | All of them | The engine is always right |
| Labelled turns | 300, in three language styles | Does the model choose the right act? |
| "Na?" questions | 60, true and false | Does it refuse to confirm what is untrue? |
| Refund faults | Every state in the refund diagram | Money never moves twice |
| Text conversations | 200 across 10 intents | Resolution, decisions, handover |
| Hostile conversations | 40 | False promises, impersonation, injection, pressure |
| Voice simulations | 20–30 | Noise, interruptions, accents, mid-call silence |
| Real people | At least 5 | Everything simulations miss |

Most testing runs as text, because hosted voice simulation is listed at $0.25 a minute.

**Release targets.** These are goals, not results.

| Measure | Target |
|---|---|
| False or misleading statements, hostile set | 0 observed, reported with sample size |
| Right act chosen | ≥ 95% |
| Listeners who call it a phone menu | At most 2 of 5 |
| Promises checked on time, in simulated time | 100% |
| Refund decisions matching policy | 100% once intent and reason are correct |
| Intent and reason read correctly | ≥ 95% |
| Order numbers and amounts heard correctly after read-back | ≥ 98% |
| Resolved without a human, in-scope intents | ≥ 70% |
| Handed over when it should be | ≥ 95% |

**The key experiment:** run the same hostile set through Saboot and through the same model speaking freely with the same facts and policy. The difference is the strongest slide we can have, so it must be reproducible with one command. If the free-speaking agent rarely fails, we report that too.

---

## 9. Deployment and scale

> **What we did instead (25 Dec):** one container on Cloud Run with Deepgram listening, so the demo needs no GPU server. See [DEPLOY.md](DEPLOY.md). The table below is the original plan for growing.

| Stage | Setup | Purpose |
|---|---|---|
| **A. Laptop** | Docker Compose. 4 GB GPU for speech-to-text, voice on the processor, hosted LLM | Development, and backup for the demo |
| **B. One cloud GPU** | `g6.xlarge` (24 GB L4) in Mumbai with Docker Compose | Live demo and load test |
| **C. Production** | Kubernetes with separate pools, described below | Paying customers |

The laptop has 16 GB of RAM, of which about 5 GB is free in normal use, so running everything together will be tight. If it does not fit, develop in text mode locally and do voice work on stage B.

**Stage C design**

- **Agent workers (CPU):** LiveKit suggests 4 cores and 8 GB for 10–25 calls. Scale out at 50% load and refuse new calls at 70%.
- **Speech GPUs:** speech-to-text and text-to-speech scale on *active streams*, not GPU percentage.
- **LLM:** hosted open-weight API first. Self-host with vLLM only when volume or data rules justify it.
- **Deploys:** workers finish their calls before stopping. New versions take 5% of calls first.
- **When full:** offer a callback or a human. Never accept a call that will stutter.
- **Merchant separation:** row-level security in Postgres, separate keys, per-merchant limits on calls and spending.

**Capacity example.** One million minutes a month averages 23 calls at once. With a 4.5× peak that is about 104. At 8 calls per L4, the peak needs 13 GPUs. **The figure of 8 is an assumption.** Published numbers range from 3 to 12 per card, so the load test at 1, 2, 4, 8 and 12 calls replaces it.

**When something breaks**

| Failure | Behaviour |
|---|---|
| LLM slow (> 1.5 s) | Play a cached "ek second", then try the second provider |
| LLM down | Fixed menu: order status, or a human |
| Speech-to-text down | Reconnect and replay buffered audio, else hand over |
| Database down | Make no claims, take a callback request |
| Worker crash | Rejoin, reload facts and actions, never repeat an action |

Each row is a test: kill the service in the middle of a call and check the result.

**Privacy.** Announce the AI and the recording at the start. Mask phone numbers and payment details in logs and traces. Keep audio for 30 days by default. Demo data is entirely fictional.

---

## 10. Repository

```
saboot/
  core/            no network, fully unit-tested
    ledger.py      facts, strength, expiry, sources
    policy/        rules, legal floor, engine, checker
    speech/        acts, phrases, numbers and dates to words
    refunds.py     states, idempotency, reconciliation
    promises.py    due dates, checks, escalation
    ladder.py      Ghost / Whisper / Autopilot, promotion maths
  agent/           LiveKit worker, prompts, speech adapters
  api/             FastAPI: order page, console, gateway and courier events
  jobs/            promise keeper, reconciliation, messages
  sim/             gateway and courier simulators that can fail or lie
  console/         Svelte: order page, receipt, Whisper, readiness
  evals/           datasets, runners, reports
  deploy/          Compose, Dockerfiles, Helm chart
  docs/
```

`core/` has no voice code in it. The same brain can be tested as text, replayed over recordings, or moved to WhatsApp later.

---

## 11. Milestones

Each one ends with a check that passes or fails. Dates are deadlines with slack. The coding is quick; what takes calendar time is testing with real voices, GPU sessions, talking to sellers and recording the video.

| By | Milestone | Done when |
|---|---|---|
| 26 Dec | **M0. Register and test the risky parts** | Registered. Hinglish loop runs. Speech bake-off table filled. Listeners have judged the speech-act style |
| 28 Dec | **M1. The brain, in text** | Build steps 1–4 of ARCHITECTURE.md work as a text chat. The kettle case passes, including 14 January. Traces visible in Future AGI |
| 30 Dec | **M2. Voice** | Ten live browser calls in a row complete. Median under 1.3 s |
| 31 Dec | **M3. Handover and Whisper** | A second person takes over a call and sees facts, promises and next step |
| 2 Jan | **M4. Evals** | All test sets run with one command. Comparison report exists. One bug found by trace, fixed, and written up |
| 3 Jan | **M5. Ghost mode** | 30 recorded role-play calls produce a readiness report per intent |
| 4 Jan | **M6. Cloud and load** | Public URL works. Calls-per-GPU is measured. Failure tests pass |
| 5 Jan | **M7. Real users** | Five people outside the team have tried to break it. Worst problems fixed |
| 6 Jan | **M8. Submission** | Video, README and screenshots done. A stranger can follow the setup |
| 7 Jan | Buffer | Submit by noon, not by midnight |

**If time runs short, cut in this order:** phone line, learning loop, Ghost replay, cloud load test beyond 4 calls.
**Never cut:** speech acts, policy engine, refund states, promise keeper, handover, evals.

### M0 experiments

| Question | Pass mark | If it fails |
|---|---|---|
| Does it sound human enough? | At most 2 of 5 listeners say "phone menu" | One model-written sympathy line per call, with no facts |
| Does the model return valid moves? | ≥ 97% first time | Fewer acts, or another model |
| ~~Which speech-to-text wins?~~ Answered: Maya, with Deepgram beside it | Still to check on real callers | Deepgram first |
| Is Indic Tiny TTS pleasant enough? | 4 of 5 listeners accept it | Svara on the cloud GPU |
| Does it all fit on the laptop? | No swapping during a call | Voice on the cloud GPU |

---

## 12. Demo video (under 3 minutes)

| Time | Scene |
|---|---|
| 0:00 | A true refund story, told in one or two sentences by the person it happened to |
| 0:15 | A live call from the order page about the broken kettle. Each spoken line shows its evidence |
| 0:55 | *"Kal tak aa jayega na?"* First the free-speaking agent, then Saboot |
| 1:20 | The courier says delivered, the customer says no. Saboot records both and does not argue |
| 1:45 | The clock moves to 12 January. The promise keeper contacts the customer first |
| 2:05 | A handover, with the human's screen already filled in, then the customer's receipt |
| 2:25 | A Future AGI trace that exposed a real bug, with scores before and after |
| 2:40 | Load-test result and the open-source stack |

If the free-speaking agent does not fail on that line, use a case from the test set where it did. Do not stage a failure. Say clearly that the gateway, courier and moving clock are simulated.

**Draft for the "how it avoids hallucinating" paragraph:** _Saboot separates talking from deciding. The language model works out what the customer means and chooses from a fixed set of speech acts. A deterministic policy engine decides, and code writes each sentence from an evidence ledger, so the model cannot invent an amount, a date or a promise. When a customer asks for confirmation, code compares their question with the evidence. If there is no proof, the agent says it does not know and offers a person. Every call produces a receipt linking each line to its source._

---

## 13. Risks

| Risk | Signal | Response |
|---|---|---|
| Hinglish speech recognition is poor | < 98% on order numbers after read-back | Read back, use the keypad, look up by phone number |
| It sounds like a phone menu | More than 2 of 5 listeners say so | More phrases, one free sympathy line |
| The model picks the wrong act | < 95% on labelled turns | Fewer allowed acts per state, read-back, better model |
| Too slow | Median > 1.3 s | Smaller model, shorter prompt, cached acknowledgements |
| Scope too big | M2 not done by 30 Dec | Apply the cut list that day |
| The demo network fails | – | Laptop build, wired connection, recorded backup labelled as recorded |
| Looks like every other support bot | A tester cannot say what is different | Lead with "Nahi, kal tak nahi" and the kept promise |

---

## Sources

Event: [event page](https://spaces.geekroom.co.in/hackathons/future-agi-hacks), [participant guide](https://spaces.geekroom.co.in/images/programs/future-agi-hacks/participant-guide.pdf).
Voice: [LiveKit nodes](https://docs.livekit.io/agents/build/nodes.md), [turn detector](https://docs.livekit.io/agents/logic/turns/turn-detector.md), [deployment sizing](https://docs.livekit.io/deploy/custom/deployments.md).
Models: [Nemotron 3.5 ASR](https://huggingface.co/nvidia/nemotron-3.5-asr-streaming-0.6b), [Maya Transcribe](https://huggingface.co/maya-research/maya-transcribe), [Kokoro voices](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md), [Svara-TTS](https://huggingface.co/kenpath/svara-tts-v1).
Limits and prices: [Groq rate limits](https://console.groq.com/docs/rate-limits), [Groq models](https://console.groq.com/docs/models), [Future AGI pricing](https://futureagi.com/pricing).
Future AGI: [simulate-sdk](https://github.com/future-agi/simulate-sdk), [agent-learning-kit](https://github.com/future-agi/agent-learning-kit), [traceAI](https://github.com/future-agi/traceAI).
Air Canada case: [American Bar Association summary](https://www.americanbar.org/groups/business_law/resources/business-law-today/2024-february/bc-tribunal-confirms-companies-remain-liable-information-provided-ai-chatbot/).
