# Who is calling, and is the photo real?

## Who may hear about an order

| Way in | How Saboot knows | What they get |
|---|---|---|
| Order page | The account that is signed in. The browser holds a random key, and the server decides whose orders it opens | Only that account's orders |
| Phone, number on an account | The phone company sends the number. `+91 00000 00102`, `00000000102` and `0000000102` are the same phone | Only that account's orders |
| Phone, unknown or hidden number | No account, or two accounts, has it | No order information, not even whether an order exists. Saboot asks them to call from their registered number or sign in. Safety warnings still work |

One example: a stranger says "मेरा केटल टूटा है". Asha has a broken kettle, but the number is not hers, so no case is opened. Rohan, a real customer, asks for `482`, which is Asha's order. He hears what he would hear for a number that does not exist.

**Limits.** The demo signs in without a password, because its customers are made up. A caller's number can be faked, so a call can never change where money or a parcel goes. Someone who fakes a number could still hear about that customer's orders. A one-time code by SMS would close this.

## Is it the right photo, and is it real?

Two steps, in this order. A picture of a wall sent as a kettle never reaches step 2.

### Step 1: is it the right item?

A vision model answers fixed questions: what is in the photo, is it the ordered item, can damage be seen, which digits are on the paper.

| It sees | Saboot |
|---|---|
| Not the kettle, or not clearly | "इस फ़ोटो में kettle साफ़ नहीं दिख रहा। kettle की फ़ोटो भेजिए, जिसमें पूरा सामान दिखे।" |
| The kettle, but no damage | Asks for a closer photo of the damaged part |
| The kettle and the damage | Goes on to step 2 |

After two such requests, the third photo goes to a person.

### Step 2: is it real, or made with AI?

| Check | Catches | Misses |
|---|---|---|
| **AI-picture detector** | Pictures that look AI-made. [An open model](https://huggingface.co/Thermostatic/community-forensics-frontier-detector-2026-08) that runs on our own server in about 0.2 seconds | About 1 in 6, see below |
| **Marks in the file** | Files that say an AI made or changed them (Content Credentials, IPTC), or that name an AI or editing program | Anything sent through a messaging app or saved as a screenshot. The marks are gone |
| **Date** | A photo taken before the delivery | Files without a date, which is most of them |
| **Used before** | The same picture sent for another order, also after resizing or saving again | Cropped or turned pictures |
| **Code on paper**, second try only | Old, borrowed and ready-made pictures. The code is random and new for each case | Someone who edits the code into a fake |

1. **Nothing suspicious:** the photo counts and the call goes on.
2. **In doubt:** "एक काग़ज़ पर 472 लिखिए, उसे kettle के पास रखिए, और दोनों की साथ में फ़ोटो भेज दीजिए।"
3. **In doubt again:** a person decides. The console shows both steps and every reason.

Saboot never says "fake" and never refuses because of a photo. If the vision model does not answer, that is a doubt too, not a pass. A customer without a photo still gets a pickup, and the item is checked at the door.

## What we measured

**The detector,** on 124 AI-made and 124 real pictures from [OpenFakeTiny](https://huggingface.co/datasets/ComplexDataLab/OpenFakeTiny), 29 December 2026:

| | AI pictures caught | Real photos doubted |
|---|---|---|
| Our first detector | 45 of 124 (36%) | 5 of 124 (4%) |
| **The one we use now** | **104 of 124 (84%)** | 5 of 124 (4%) |
| The same, after saving again as a messaging app does | 102 of 124 (82%) | 5 of 124 (4%) |
| The same, small and badly saved | 100 of 124 (81%) | 2 of 124 (2%) |

Read this with care. All 5 real photos it doubted are among the 38 everyday ones, so there it is 13%. The other 86 come from ImageNet, which it was trained on. Its training also included pictures from many of the same AI programs. On a small set of the newest programs its makers report 88%, and 48% after heavy editing. So it may ask for a second photo. It may never decide.

**Both steps together, with the live vision model,** 15 checks on 11 of these pictures:

| Sent | Result |
|---|---|
| 4 pictures as "my kettle", none of them a kettle | 4 of 4 stopped at step 1 |
| 7 AI-made pictures of the item we asked for | 6 of 7 doubted in step 2. Our first detector caught 0 of the same 7 |
| 4 real photos of the item we asked for | 4 of 4 passed. One was close: 58%, and the limit is 65% |

The "items" were what the pictures show, such as a kite or patio furniture, not products of the shop.

**Not measured:** real photos of broken products, and AI pictures of the right broken product. We have neither set. To try your own: `python evals/photos.py "steel kettle" photo1.jpg photo2.jpg`

## Settings

| | |
|---|---|
| `GROQ_API_KEY` | The vision model. Free: about 3 photos a minute and 100 a day. After that every photo gets a doubt and ends with a person |
| `deploy/get_models.py` | Downloads the detector, 44 MB. Without it that check is skipped, and the record says nothing about it |
| `SABOOT_CALLERS`, `SABOOT_APP_ACCOUNT` | Which demo customer your own phone or calling app stands for ([PHONE.md](PHONE.md)) |

The picture is made small and saved again before it goes to the vision model, so the place and phone data in it stay on our server. The free service is for the demo, not for real customers' photos.

On the demo page, **Use a sample photo** skips the check and says so in the record. A real shop must remove it. **Try an AI-made sample** sends a drawing that carries an AI mark. It shows no item, so step 1 is skipped, and the record says that too. Step 2 is the real one.

Code: [callers.py](../saboot/core/callers.py), [photo.py](../saboot/agent/photo.py). Attacks tried against them: [test_callers.py](../tests/test_callers.py), [test_photo.py](../tests/test_photo.py).
