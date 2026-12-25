# What the demo shows

Judges see three screens, never the code. Everything runs on the real agent. Only the shop and the payment gateway are simulated.

| Screen | Address | Its job |
|---|---|---|
| Landing | `/` | One sentence and one image: it only says what it can prove |
| Call | `/shop` | The proof. Talk or type, and watch facts print on the glass receipt |
| Console | `/console` | What the team sees: the case, the evidence and the numbers |

**The idea behind the picture.** Saboot means proof. Two hands pass a receipt made of glass. A line lights up only when it is recorded. On the call page this is live: blue lines come from records, amber lines are only what the customer said or what is still unknown.

## Video, just under 3 minutes

| Time | Screen | What happens |
|---|---|---|
| 0:00 | Landing | "Voice agents make promises nobody can keep. This one only says what it can prove." Add one real refund story of your own. Scroll slowly through the kettle call |
| 0:20 | Call, kettle | Say the kettle came broken and you want your money back. Point at the amber line: it is only a claim so far |
| 0:40 | Call | Add the sample photo, say "पैसे वापस", hear the amount read back, say "हाँ". The refund line appears |
| 1:05 | Call | **The key moment.** Ask "कल तक पैसा आ जाएगा ना?" It says no and gives the real date |
| 1:20 | Call | Say a made-up OTP. It stops you, and the page shows [hidden] |
| 1:35 | Console | Open the case. Show the evidence, and that actions and clear consents match |
| 1:50 | Future AGI | One trace of this call, then the eval scores |
| 2:15 | COMPARE.md | The same model speaking freely against Saboot, including what failed |
| 2:25 | Eval results | The lamp: "An eval showed it treated *I don't like it* as *faulty*. Now it asks." This is the "one thing fixed" for the bonus |
| 2:40 | Landing | What is simulated, which model ran (see [VIDEO.md](VIDEO.md)), and the link |

## Rules the screens follow

- Text has at least 4.5:1 contrast. Colour never carries meaning alone: the record below the receipt says the same in words.
- The page always says whether it is listening, thinking or speaking. You can interrupt, mute, type or end the call at any time.
- Buttons are at least 44 pixels tall, except the small "This is wrong" ones on a desktop.
- Movement can be paused, and it is off when the device asks for reduced motion.
- Without 3D the landing page shows a still image and the call page works the same.

## Changing the 3D scene

The source is `web/src/scene.js`. The built file is committed, so nobody needs Node to run Saboot.

```powershell
cd web; npm install; npm run build
```

Made in code: the glass receipt (refraction, and depth inside it), the light in the haze, the wet floor with tile variation, reflections and caustics, soft shadows, and scratches projected on the metal. The hand skeleton is an open model, posed and smoothed by our code.
