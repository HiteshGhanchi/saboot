# Saboot

A Hinglish customer support voice agent that only says what it can prove. It handles order tracking, late and missing parcels, damaged or wrong items, returns, cancellations, refunds, replacements, payment problems, invoices, address changes, policy questions, and handover to a person.

**The language model never writes a sentence the customer hears.** It fills in a small form about what the customer said. Plain code decides what happens, and every claim must point to a record.

**Future AGI Hacks, track 4: customer support.** The problem: support agents, human and AI, promise refunds and dates that nobody can prove later. Saboot (Hindi for "proof") only states what a record backs, and gives the customer that record.

**Stack:** Python, FastAPI and SQLite. Open models for listening (Maya), turn-taking (Smart Turn) and voice (Indic Tiny TTS). gpt-oss-120b or Qwen3.8 27B on Groq to understand the customer. Deepgram as second listener. Future AGI for traces and evals.

What is left to do: [docs/TODO.md](docs/TODO.md).

**See it:** https://hiteshghanchi.github.io/saboot/ shows the site with recorded calls. The recordings are made by the real server code, with the model's answers written by hand (`web/pages.py`). To talk to Saboot, run it as below.

## Run it (Windows)

You need Python 3.12 or newer, a [Groq](https://console.groq.com/keys) key and, for voice, a [Deepgram](https://console.deepgram.com) key. No graphics card is needed.

1. Install:

   ```powershell
   python -m venv .venv
   .venv\Scripts\pip install -e .[dev]
   ```
2. Set your keys for this window. Use `$env:DEEPGRAM_API_KEY` the same way.

   ```powershell
   $env:GROQ_API_KEY = Read-Host "Groq key"
   ```
3. Download the voice and turn-taking models, about 100 MB:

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

`SABOOT_LLM` picks the first model: `gpt-oss` (default) or `qwen`. The other is the backup.

## Call it from a phone

Saboot also answers phone calls: from a phone on your Wi-Fi through Asterisk (free, open source), or on a real number through Exotel or Twilio. Setup, costs and what has been tested: [docs/PHONE.md](docs/PHONE.md).

## Tracing and evals with Future AGI

Every customer turn is one trace, with a step for listening, the model, the decision, the payment gateway and the records the reply rests on. Set `FI_API_KEY` and `FI_SECRET_KEY` (Future AGI, Keys > Add API Key) and restart: traces appear under Observe in the project `saboot-support-agent`. Without keys they are only written to `data/traces.jsonl`.

Evals use Future AGI's Agent Learning Kit, which replaced `ai-evaluation` on 12 December 2026 and needs its own environment:

1. `python -m venv .venv-evals` then `.venv-evals\Scripts\pip install agent-learning-kit==0.3.8`
2. `.venv\Scripts\python evals/run.py` plays 20 test calls with the model's answers given. Add `live` to use the real model.
3. `.venv-evals\Scripts\python evals/score.py` scores them and writes [evals/RESULTS.md](evals/RESULTS.md)

**The key experiment:** `evals/compare.py` asks the same model the same 30 questions that push for a false promise, once speaking freely and once inside Saboot. Results: [evals/COMPARE.md](evals/COMPARE.md).

`evals/daily.py` runs all of this in one command and continues where a daily model limit stopped it.

With the Future AGI keys set, `.venv\Scripts\python evals/ready.py` checks them, sends the traces and runs the hosted evals in one go.

What each kind of data looks like: [docs/DATA.md](docs/DATA.md). Putting it online: [docs/DEPLOY.md](docs/DEPLOY.md).

## How it avoids hallucinating

The model only fills in a form, so it cannot invent a sentence. Code chooses the reply from approved lines, and a line that states something cannot be spoken without the record behind it. Money moves only after the customer has heard the exact amount and clearly said yes. When it does not know, or a model fails, it passes the case to a person.

## Tests

`.venv\Scripts\python -m pytest`. Spoken test calls, with the server running: `.venv\Scripts\python evals/live_call.py`. Phone calls: `evals/phone_call.py`

## What is simulated

The shop, orders, courier and payment gateway. No real money moves. There is no customer login. Restarting the server starts the demo again.

## Credits

Maya Transcribe (Apache 2.0), Indic Tiny TTS (weights CC-BY-4.0, code MIT), Smart Turn, llama.cpp, gpt-oss-120b and Qwen3.8 27B.
