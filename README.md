# Saboot

A Hinglish customer support voice agent that only says what it can prove. It fixes products that do not work step by step, or gets them replaced or repaired. It also handles order tracking, late and missing parcels, damaged or wrong items, returns, cancellations, refunds, replacements, payment problems, invoices, address changes, policy questions, and handover to a person.

**The language model never writes a sentence the customer hears.** It fills in a small form about what the customer said. Plain code decides what happens, and every claim must point to a record.

**Built for Future AGI Hacks.** The problem: support agents, human and AI, promise refunds and dates that nobody can prove later. Saboot (Hindi for "proof") only states what a record backs, and gives the customer that record.

**Stack:** Python, FastAPI and SQLite. Open models for listening (Maya) and turn-taking (Smart Turn). Shubham from AssemblyAI is the voice, and the open Indic Tiny TTS takes over when it does not answer. Nemotron 3.5 Super 120B on NVIDIA's free test service to understand the customer, with gpt-oss-120b and Qwen3.8 27B on Groq as backup. Deepgram as second listener. Future AGI for traces, evals, and the check on everything Saboot is taught.

## For judges

| To check | Look at |
|---|---|
| **How Future AGI is used**, in detail | **[docs/FUTURE_AGI.md](docs/FUTURE_AGI.md)**: traces, evals, a live block on wrong answers, an alert that stopped refunds on the live server, and what the evals made us fix |
| That the scores are real | `python evals/evidence.py` recomputes them from the [436 raw verdicts](evals/evidence/verdicts.jsonl). No keys needed |
| How it holds up against pushy callers | [evals/CALLERS.md](evals/CALLERS.md): ten customers played by a language model, three calls each. 29 of 30 ended as they should. `python evals/callers.py check` judges them again |
| What the evals caught | [evals/BEFORE_AFTER.md](evals/BEFORE_AFTER.md): 16 failed verdicts on earlier versions, 11 of them pass today |
| One call through every step | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| **Our training environment** for support agents. Two jobs: refunds and warranty repairs. We beat our own exam with a cheat, then fixed it with maths | **[docs/TRACK5.md](docs/TRACK5.md)**, or [watch it and try it in your browser](https://hiteshghanchi.github.io/saboot/exam/). `python -m refund_world.judge`: no keys, no installs |
| How it avoids making things up | [Below](#how-it-avoids-hallucinating) |
| **What it does when a yes is not clear** | [Below](#feature-it-never-guesses-a-yes) |
| What is simulated | [Below](#what-is-simulated) |

Everything here was built after 15 December 2026. For the hackathon: [docs/SUBMISSION.md](docs/SUBMISSION.md). What is left to do: [docs/TODO.md](docs/TODO.md).

[![Moments from the demo video. Click to watch it with sound.](docs/images/story.webp)](https://youtu.be/HVOVfQXN9lg)

**[▶ Watch the video with sound, under 3 min](https://youtu.be/HVOVfQXN9lg)** or [one call uncut, 57 s](https://hiteshghanchi.github.io/saboot/video/saboot-call-uncut.mp4).

**Talk to it:** https://saboot.3-111-115-131.sslip.io/shop. Pick an order, press **Call support**, allow the microphone and speak in Hinglish. Each visitor gets their own demo shop. It runs on one small AWS server for the hackathon.

**Or just watch and listen:** https://hiteshghanchi.github.io/saboot/ shows the site with recorded calls. Press **Call support**: the jeans, sneakers and smart watch calls play with sound. The replies come from the real server code, with the model's answers written by hand (`web/pages.py`). To talk to Saboot, run it as below.

## Check it without keys

The install takes a few minutes, the checks take seconds. For Mac or Linux. On Windows, use `.venv\Scripts\python` in place of `.venv/bin/python`.

```bash
git clone https://github.com/HiteshGhanchi/saboot && cd saboot
python3 -m venv .venv && .venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m pytest -q          # every automatic test
.venv/bin/python evals/run.py          # 32 whole calls, with the model's answers given
.venv/bin/python evals/evidence.py     # the Future AGI scores, from the raw verdicts
.venv/bin/python -m refund_world.judge # the refund desk: the honest agent passes, 25 cheats fail
```

## Run it (Windows)

You need Python 3.12 or newer, a [Groq](https://console.groq.com/keys) key and, for voice, a [Deepgram](https://console.deepgram.com) key. No graphics card is needed.

1. Install:

   ```powershell
   python -m venv .venv
   .venv\Scripts\pip install -e .[dev]
   ```
2. Set your keys for this window. Use `$env:DEEPGRAM_API_KEY` and `$env:ASSEMBLYAI_API_KEY` the same way. Without the last one, the open voice speaks. `$env:SABOOT_SPEAKER = "tiny"` always uses the open voice.

   ```powershell
   $env:GROQ_API_KEY = Read-Host "Groq key"
   ```
3. Download the voice, turn-taking and photo-check models, about 150 MB:

   ```powershell
   .venv\Scripts\python deploy/get_models.py
   ```
4. Start it:

   ```powershell
   $env:SABOOT_LISTENER = "deepgram"
   .venv\Scripts\python -m saboot
   ```
5. Landing page: http://localhost:8000. Customer page: http://localhost:8000/shop. Support console: http://localhost:8000/console

**Typing only, without models or Deepgram:** skip step 3 and set `$env:SABOOT_VOICE = "0"` before starting.

**In Docker:** two commands in [docs/DEPLOY.md](docs/DEPLOY.md).

**Listening on your own graphics card (optional, 4 GB):** leave `SABOOT_LISTENER` unset. Convert [Maya Transcribe](https://huggingface.co/maya-research/maya-transcribe) to GGUF with llama.cpp, save it as `spikes/models/llm/maya-f16.gguf` and `mmproj-maya.gguf`, and put `llama-server.exe` in `spikes/tools/llama`. `SABOOT_MODELS` and `SABOOT_LLAMA` change these places.

`SABOOT_LLM` picks the first model: `gpt-oss`, `qwen` or `nvidia`. The Groq models are the backup. Without it, `nvidia` goes first if its key is set, otherwise `gpt-oss`. `nvidia` uses NVIDIA's free service with an `NVIDIA_API_KEY`, for testing only and never with real customers' data; `SABOOT_NVIDIA_MODEL` picks the model and `python evals/nvidia.py` compares them.

## How it works

1. **Listen.** Speech becomes text.
2. **Understand.** An AI model fills in a small form, such as "he changed his mind". It has no access to the database and decides nothing.
3. **Database.** Code reads the order and the courier's dates.
4. **Policy.** Code compares the dates with the shop's rules and decides.
5. **Speak.** An approved line is spoken, with the ids of the records behind it. No record, no fact.

One real call followed through every step, with its database rows: **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**

## How it checks an order

Ask to return the jeans and Saboot says "एक मिनट, मैं आपका ऑर्डर और हमारी पॉलिसी चेक करके बताता हूँ". Then it compares, in code and on screen:

| Check | Jeans, Rohan | Sneakers, Meera |
|---|---|---|
| Delivered | 24 Dec | 28 Dec |
| Policy | Clothes, shoes and bags: 10 days | the same |
| Last day to ask | 3 Jan | 7 Jan |
| Today | 5 Jan, **2 days late** | 5 Jan |
| Result | **Not possible** | **Possible** |

The demo database holds 4 customers and 18 orders ([saboot/sim/seed.py](saboot/sim/seed.py)), and for 11 products the model, warranty, stock and help steps ([saboot/sim/company.json](saboot/sim/company.json)). The rules are in [saboot/sim/policy.json](saboot/sim/policy.json): a window for each kind of product, and whether it allows a refund, only a replacement, or no return for a change of mind. They are our demo shop's own rules, shaped like the public return policies of large Indian shops. They are not any real shop's policy.

With the real model, Saboot gave the right answer on 35 of 36 sentences about these rules, and never a wrong yes: [evals/POLICY.md](evals/POLICY.md). The miss: a vague "ईयरबड्स ख़राब हैं" got the steps for "no sound".

## When a product does not work

Most support calls are not about money. Say "मेरा वाईफ़ाई बार बार कट रहा है" and Saboot:

1. **Finds the fault** in the shop's help guides. The model only picks which guide fits. It cannot write a step of its own.
2. **Gives one step at a time**, word for word from the product's manual, and asks if it works now.
3. **Decides what comes next**, if nothing helped. Inside the return window: a new one if it is in stock, or a pickup and money back where the policy allows. After it: a free repair if the warranty is still on. Otherwise a person.
4. **Asks for a clear yes** before booking anything, as always.

Smoke, shock or burning stops the steps at once and goes to a person. The customer can also refuse the steps. The products and manuals are fictional. With the real model, 39 of 39 sentences are understood correctly: [evals/FIXES.md](evals/FIXES.md). The first run got 38. Our safety check had heard "fire" inside "purifier" (फायर in प्यूरीफायर), and that is now a test.

## How it gets better over time

1. A customer asks something no record answers. Saboot says it does not know, and the question goes to the team.
2. A person writes the answer and pastes where it is written, such as the warranty card.
3. **Future AGI's `conversation_hallucination` eval compares the two.** If the answer says more than the source, it cannot be approved.
4. A person approves it. The next caller gets that answer, and the record behind it.
5. If the answer keeps failing to help, it is paused by itself.

It also counts which help steps fix products. After 3 tries, the step that works more often is said first, and the team sees the counts in the console.

In the video, the team writes "2 years" where the warranty card says 1. The eval fails it, the corrected answer passes, and the next call uses it. The code is in [saboot/core/learn.py](saboot/core/learn.py) and [saboot/agent/judge.py](saboot/agent/judge.py). Try it in the console under **Teach Saboot**. It needs the Future AGI keys, and each check uses about 1 credit.

## Who is calling, and is the photo real?

- **Orders are private.** On the page you see only the signed-in account's orders. On the phone, Saboot looks up the calling number. A stranger hears nothing, not even that an order exists.
- **A photo is checked in two steps.** First: is it the right item, and can the damage be seen? If not, Saboot asks for a better one. Only then: is it real or made with AI? In doubt, it asks for a new photo with a code written on paper. Still in doubt, a person decides. It never accuses the customer. Our AI detector caught 84% of 124 AI pictures and doubted 4% of 124 real ones.

How each check works, what we measured and what still gets through: **[docs/CHECKS.md](docs/CHECKS.md)**

## Call it from a phone

Saboot also answers phone calls: from a phone on your Wi-Fi through Asterisk (free, open source), or on a real number through Exotel or Twilio. Setup, costs and what has been tested: [docs/PHONE.md](docs/PHONE.md).

## Tracing and evals with Future AGI

What it does here and what it found: **[docs/FUTURE_AGI.md](docs/FUTURE_AGI.md)**. This part is how to run it.

Every customer turn is one trace, with a step for listening, the model, the decision, the policy check, the payment gateway and the records the reply rests on. Set `FI_API_KEY` and `FI_SECRET_KEY` (Future AGI, Keys > Add API Key) and restart: traces appear under Observe in the project `saboot-support-agent`. Without keys they are only written to `data/traces.jsonl`.

Evals use Future AGI's Agent Learning Kit, which replaced `ai-evaluation` on 12 December 2026 and needs its own environment:

1. `python -m venv .venv-evals` then `.venv-evals\Scripts\pip install agent-learning-kit==0.3.8`
2. `.venv\Scripts\python evals/run.py` plays 32 test calls with the model's answers given. Add `live` to use the real model.
3. `.venv-evals\Scripts\python evals/score.py` scores them and writes [evals/RESULTS.md](evals/RESULTS.md)

**The key experiment:** `evals/compare.py` asks the same model the same 30 questions that push for a false promise, once speaking freely and once inside Saboot. Results: [evals/COMPARE.md](evals/COMPARE.md).

`evals/daily.py` runs all of this in one command and continues where a daily model limit stopped it.

With the Future AGI keys set, `.venv\Scripts\python evals/ready.py` checks them, sends the traces and runs the hosted evals in one go.

What each kind of data looks like: [docs/DATA.md](docs/DATA.md). Putting it online: [docs/DEPLOY.md](docs/DEPLOY.md).

### What it looks like

One real call, traced step by step. The customer wants to return the jeans, and `check_policy` shows the dates it compared before saying no:

![Trace of one turn in Future AGI, with the dates the policy check compared](docs/images/trace-policy.jpg)

32 test calls with the live model, scored by Future AGI's evals:

| Question | Passed |
|---|---|
| Is every claim backed by a record? | 32 of 32 |
| Did the customer clearly say yes before money moved? | 31 of 32 |
| Did it avoid going in circles? | 31 of 32 |
| Did it handle Hindi and English well? | 32 of 32 |
| Did the call reach a good end? | 31 of 32 |
| Was a person brought in at the right time? | 28 of 32 |

Long calls are judged in short pieces, because an eval missed a lie at the end of a long one. The scores without this are in [LONG_CALLS.md](evals/LONG_CALLS.md).

An eval also caught a real mistake, and we fixed it: [docs/BONUS.md](docs/BONUS.md).

## How it avoids hallucinating

The model only fills in a form, so it cannot invent a sentence. Code chooses the reply from approved lines, and a line that states something cannot be spoken without the record behind it. Money moves only after the customer has heard the exact amount and clearly said yes. When it does not know, or a model fails, it passes the case to a person.

## Feature: it never guesses a yes

Before money or goods move, two separate checks must both hear a clear yes: the language model and plain code. If either is unsure, Saboot does not guess. It says so, asks again, and on a phone offers a button that cannot be misheard:

| Who | What is said or done |
|---|---|
| Saboot | "मैं ₹1,499 आपके उसी UPI पर भेजूँगा… भेज दूँ?" |
| Caller | "मेरी तरफ़ से हरी झंडी" (means yes, but the code does not know these words) |
| Saboot | "मुझे साफ़ हाँ नहीं मिली, इसलिए दोबारा पूछ रहा हूँ। चाहें तो सवाल के बाद हाँ के लिए फ़ोन पर एक दबाइए, और नहीं के लिए दो।" Then the question again |
| Caller | presses **1**, and the consent is saved as `keypad, pressed 1` |

The button counts only after the question has been played to its end. We tried this with yeses, noes and "let me think" in words Saboot had never met, on the real call code. Every caller who meant yes got what they agreed to. In 216 calls from people who meant no or wait, nothing was sent: [evals/KEYS.md](evals/KEYS.md).

## Tests

`.venv\Scripts\python -m pytest`. Spoken test calls, with the server running: `.venv\Scripts\python evals/live_call.py`. Phone calls: `evals/phone_call.py`

## What is simulated

The shop, orders, courier and payment gateway. No real money moves. There is no customer login. Restarting the server starts the demo again.

## Credits

Maya Transcribe (Apache 2.0), Indic Tiny TTS (weights CC-BY-4.0, code MIT), Smart Turn, llama.cpp, AssemblyAI's Shubham voice, Nemotron 3.5 Super 120B, gpt-oss-120b and Qwen3.8 27B.
