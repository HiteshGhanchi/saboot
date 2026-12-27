# What the demo shows

Judges see three screens, never the code. Everything runs on the real agent. Only the shop and the payment gateway are simulated.

| Screen | Address | Its job |
|---|---|---|
| Landing | `/` | One sentence and one image: anyone can promise, Saboot proves it |
| Call | `/shop` | The proof. Press Call support and talk, and watch it check the order beside the call |
| Console | `/console` | What the team sees: the case, the evidence, the numbers, and Teach Saboot |

**The idea behind the picture.** A torn parcel sits on a power line above the city: an order that arrived damaged, a long way from anyone who can fix it. Its label is the order from the demo call. The tag on it is checked. Across the site, outlined words are only claimed and solid words are on record. The call page does the same: what the customer says is marked "claimed" until there is a record.

## Show it live, 4 minutes

1. `/shop`, signed in as **Rohan**, jeans, **Call support**: "ये जींस पसंद नहीं आई, वापस करनी है". It checks, and says no: 2 days late.
2. Sign in as **Meera**, sneakers: "जूते टाइट हैं, वापस करने हैं". The same policy, but in time. Say "हाँ".
3. Back to **Rohan**, smart watch: "इस पर वारंटी कितनी है?". It does not know, and notes it.
4. `/console`, **Teach Saboot**. Write "2 साल" with a source that says 1 year. The eval fails it. Correct it, check, approve.
5. Call about the watch again. Now it knows.
6. Open the trace of step 1 in Future AGI and click `check_policy`.

Step 4 uses about 2 Future AGI credits.

**If there is time**, sign in as **Kabir**, wifi router: "वाईफ़ाई बार बार कट रहा है". It gives a step from the manual. Say it did not help, twice, and it finds the warranty and offers a free repair.

## The video, 3 min

The narrator speaks English and the calls are in Hinglish, all with English captions. There is no music.

| Time | What happens |
|---|---|
| 0:00 | Saboot: a support agent that never says what it can't prove |
| 0:07 | **Not possible.** A real call from the website: jeans, 2 days late |
| 0:37 | **Inside that call:** speech to text, the form the model fills in, the database rows, the policy sum, the line with its records |
| 1:14 | The policy file, one line for each kind of product |
| 1:25 | **Possible.** Same policy, another customer. It acts only after her yes |
| 1:48 | A question it cannot answer goes to the team |
| 2:02 | **How it improves.** Future AGI's eval stops a wrong answer, passes the right one, and the next call uses it |
| 2:32 | The trace of the jeans call, down to the dates it compared |
| 2:38 | The mistake an eval caught, then the same test passing |
| 2:49 | The same agent on the phone. Anyone can promise. Saboot proves it |

The calls, the database rows, the evals and the trace are real. The team's wrong answer was typed on purpose. The calls are shortened, and the video says so. A second video shows the jeans call uncut.

**To make it again**, with Chrome installed, the server running and the demo reset, film the scenes. `teach` uses about 2 Future AGI credits:

```powershell
.venv\Scripts\python web/film.py data/film late intime ask teach again
```

Then record the narrator (needs `soundfile`), work out the timing, draw the pictures and join them (needs `av`):

```powershell
python web/voices.py data/film/voice
```

```powershell
.venv\Scripts\python web/tell.py plan data/film
```

```powershell
.venv\Scripts\python web/tell.py draw data/film 0 1
```

```powershell
python web/tell.py join data/film data/video/saboot-story.mp4
```

The words are in `web/story.py` and the scenes in `web/stage.html`. The narrator and the customer are AssemblyAI voices, and Saboot speaks with its own voice. If the calls change, run `web/tell.py sounds` too, so the recorded calls on GitHub Pages match.

## Rules the screens follow

- Text keeps strong contrast. Colour never carries meaning alone: a claim also has the word "claimed" on it.
- The page always says whether it is listening, thinking or speaking. You can interrupt, mute, type or end the call at any time.
- Buttons are at least 44 pixels tall, except the small "This is wrong" ones.
- Nothing moves on its own. The hero picture shifts slightly with the mouse, and not at all when the device asks for reduced motion.

## Changing the pictures

The parcel and the city are made by `web/art/parcel.py` in Blender 4.5, and the label by `web/art/label.py`, with no outside models. The two photos are CC0 and are recoloured by `web/art/photos.py`. The finished files are in `saboot/api/static`, so nobody needs Blender to run Saboot. Credits are in `LICENSES.txt` there.
