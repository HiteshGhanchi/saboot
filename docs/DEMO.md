# What the demo shows

Judges see three screens, never the code. Everything runs on the real agent. Only the shop and the payment gateway are simulated.

| Screen | Address | Its job |
|---|---|---|
| Landing | `/` | One sentence and one image: anyone can promise, Saboot proves it |
| Call | `/shop` | The proof. Talk or type, and watch the record fill up beside the call |
| Console | `/console` | What the team sees: the case, the evidence and the numbers |

**The idea behind the picture.** A torn parcel sits on a power line above the city: an order that arrived damaged, a long way from anyone who can fix it. Its label is the order from the demo call. The tag on it is checked. Across the site, outlined words are only claimed and solid words are on record. The call page does the same: what the customer says is marked "claimed" until there is a record.

## Video, just under 3 minutes

| Time | Screen | What happens |
|---|---|---|
| 0:00 | Landing | "Voice agents make promises nobody can keep. This one only says what it can prove." Add one real refund story of your own. Scroll slowly through the kettle call |
| 0:20 | Call, kettle | Say the kettle came broken and you want your money back. Point at the "claimed" mark: nothing is proven yet |
| 0:40 | Call | Add the sample photo, say "पैसे वापस", hear the amount read back, say "हाँ". The refund appears in the record |
| 1:05 | Call | **The key moment.** Ask "कल तक पैसा आ जाएगा ना?" It says no and gives the real date |
| 1:20 | Call | Say a made-up OTP. It stops you, and the page shows [hidden] |
| 1:35 | Console | Open the case. Show the evidence, and that actions and clear consents match |
| 1:50 | Future AGI | One trace of this call, then the eval scores |
| 2:15 | COMPARE.md | The same model speaking freely against Saboot, including what failed |
| 2:25 | Eval results | The lamp: "An eval showed it treated *I don't like it* as *faulty*. Now it asks." This is the "one thing fixed" for the bonus |
| 2:40 | Landing | What is simulated, which model ran (see [VIDEO.md](VIDEO.md)), and the link |

## Rules the screens follow

- Text keeps strong contrast. Colour never carries meaning alone: a claim also has the word "claimed" on it.
- The page always says whether it is listening, thinking or speaking. You can interrupt, mute, type or end the call at any time.
- Buttons are at least 44 pixels tall, except the small "This is wrong" ones.
- Nothing moves on its own. The hero picture shifts slightly with the mouse, and not at all when the device asks for reduced motion.

## Changing the pictures

The parcel and the city are made by `web/art/parcel.py` in Blender 4.5, and the label by `web/art/label.py`, with no outside models. The two photos are CC0 and are recoloured by `web/art/photos.py`. The finished files are in `saboot/api/static`, so nobody needs Blender to run Saboot. Credits are in `LICENSES.txt` there.
