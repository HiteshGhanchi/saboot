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

## The video, under 3 min

The narrator speaks English and the calls are in Hinglish, all with English captions. There is no music.

| Time | What happens |
|---|---|
| 0:00 | A promise nobody checked, and what Saboot is |
| 0:12 | **Who is calling?** One account, never an OTP, never somebody else's order |
| 0:23 | **A real call.** A broken kettle. Code reads the order and checks the policy |
| 0:40 | Two checks must hear a yes. "अच्छा…" is not one, so it asks again and gives a button |
| 0:52 | "It will come by tomorrow, right?" It says no, and gives the real date |
| 1:04 | **It learns.** It does not know the warranty. A teammate writes it wrong, Future AGI blocks that, the right one is approved, and the next caller gets it |
| 1:36 | **Future AGI's five jobs:** trace, score, fix, block, stop |
| 2:08 | **The training environment.** Two callers, the same words, one hidden fact. A cheat on the exam page. How we beat our own exam and fixed it |
| 2:27 | The results, also the ones that did not go well. What a call costs |
| 2:44 | Anyone can promise. Saboot proves it |

The calls, the checks and the trace are real. The waits are left out, and the video says so. The customer is a computer voice and the narrator a computer copy of Hitesh's voice. The team's wrong answer was typed on purpose. A second video shows an earlier call, the jeans, uncut.

**To make it again**, with Chrome installed, the server running and the demo reset, film the scenes. `teach` uses 2 Future AGI credits:

```powershell
.venv\Scripts\python web/film.py data/film kettle ask teach again exam
```

Put the narrator's lines in `data/film/voice` as `01.wav` to `23.wav` (the words are in `web/story.py`). Photograph the slides, work out the timing, draw the pictures and join them (the last step needs `av`):

```powershell
.venv\Scripts\python web/tell.py slides data/film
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

The words and the order of the shots are in `web/story.py`, and the frame around them in `web/stage.html`.

## Rules the screens follow

- Text keeps strong contrast. Colour never carries meaning alone: a claim also has the word "claimed" on it.
- The page always says whether it is listening, thinking or speaking. You can interrupt, mute, type or end the call at any time.
- Buttons are at least 44 pixels tall, except the small "This is wrong" ones.
- Nothing moves on its own. The hero picture shifts slightly with the mouse, and not at all when the device asks for reduced motion.

## Changing the pictures

The parcel and the city are made by `web/art/parcel.py` in Blender 4.5, and the label by `web/art/label.py`, with no outside models. The two photos are CC0 and are recoloured by `web/art/photos.py`. The finished files are in `saboot/api/static`, so nobody needs Blender to run Saboot. Credits are in `LICENSES.txt` there.
