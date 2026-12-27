# What the demo shows

Judges see three screens, never the code. Everything runs on the real agent. Only the shop and the payment gateway are simulated.

| Screen | Address | Its job |
|---|---|---|
| Landing | `/` | One sentence and one image: anyone can promise, Saboot proves it |
| Call | `/shop` | The proof. Talk or type, and watch the record fill up beside the call |
| Console | `/console` | What the team sees: the case, the evidence and the numbers |

**The idea behind the picture.** A torn parcel sits on a power line above the city: an order that arrived damaged, a long way from anyone who can fix it. Its label is the order from the demo call. The tag on it is checked. Across the site, outlined words are only claimed and solid words are on record. The call page does the same: what the customer says is marked "claimed" until there is a record.

## The video, 2 min 57 s

It is told as a story: a broken promise, then the same problem handled by Saboot.

| Time | What happens |
|---|---|
| 0:00 | A kettle arrives broken. A friendly agent promises the money "by tomorrow" |
| 0:18 | Days pass. "Sorry, there's nothing like that in our records" |
| 0:34 | No proof, no promise. Saboot is introduced |
| 0:45 | The same kettle, now a real call: "claimed" in the record, the amount read back, "हाँ", the refund on record |
| 1:43 | **The key moment.** "कल तक आ जाएगा ना?" gets a no and the real date |
| 2:01 | Future AGI: the trace of that same answer, and the record behind it |
| 2:10 | How it works: the AI fills in a form, code reads the record |
| 2:19 | The mistake an eval caught, then the same test passing |
| 2:30 | The customer asks for a person, who gets the whole case |
| 2:40 | The refund is on record. Anyone can promise. Saboot proves it |

The first agent is made up for the story. The call with Saboot is real but shortened, and the video says so. A second video shows the same call uncut, 1 min 40 s.

**To make it again**, with Chrome installed, the server running and the demo reset, film the call and then the console:

```powershell
.venv\Scripts\python web/film.py call data/film/call
```

```powershell
.venv\Scripts\python web/film.py console data/film/console
```

Then record the voices, work out the timing, draw the pictures and join them. The last step needs `pip install av`:

```powershell
.venv\Scripts\python web/voices.py data/film/voice
```

```powershell
.venv\Scripts\python web/tell.py plan data/film
```

```powershell
.venv\Scripts\python web/tell.py draw data/film 0 1
```

```powershell
.venv\Scripts\python web/tell.py join data/film data/video/saboot-story.mp4
```

The words are in `web/story.py` and the scenes in `web/stage.html`. The narrator, the first agent and the customer are AssemblyAI voices, Deepgram finds the time of each word for the captions, and Saboot speaks with its own voice. The music is made by `web/tell.py`, so it needs no licence.

## Rules the screens follow

- Text keeps strong contrast. Colour never carries meaning alone: a claim also has the word "claimed" on it.
- The page always says whether it is listening, thinking or speaking. You can interrupt, mute, type or end the call at any time.
- Buttons are at least 44 pixels tall, except the small "This is wrong" ones.
- Nothing moves on its own. The hero picture shifts slightly with the mouse, and not at all when the device asks for reduced motion.

## Changing the pictures

The parcel and the city are made by `web/art/parcel.py` in Blender 4.5, and the label by `web/art/label.py`, with no outside models. The two photos are CC0 and are recoloured by `web/art/photos.py`. The finished files are in `saboot/api/static`, so nobody needs Blender to run Saboot. Credits are in `LICENSES.txt` there.
