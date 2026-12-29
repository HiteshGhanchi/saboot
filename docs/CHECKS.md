# Who is calling, and is the photo real?

## Who may hear about an order

| Way in | How Saboot knows | What they get |
|---|---|---|
| Order page | The account that is signed in. The browser holds a random key, and the server decides whose orders it opens | Only that account's orders |
| Phone, number on an account | The phone company sends the number. `+91 00000 00102`, `00000000102` and `0000000102` are the same phone | Only that account's orders |
| Phone, unknown or hidden number | No account, or two accounts, has it | No order information, not even whether an order exists. Saboot asks them to call from their registered number or sign in. Safety warnings still work |

One example: a stranger says "मेरा केटल टूटा है". Asha has a broken kettle, but the number is not hers, so no case is opened. Rohan, a real customer, asks for `482`, which is Asha's order. He hears what he would hear for a number that does not exist.

**Limits.** The demo signs in without a password, because its customers are made up. A caller's number can be faked, so a call can never change where money or a parcel goes. Someone who fakes a number could still hear about that customer's orders. A one-time code by SMS would close this.

## Is the photo real?

No single check can tell. Each one does only what it is good at:

| Check | Catches | Misses |
|---|---|---|
| **Marks in the file** | Files that say an AI made or changed them (Content Credentials, IPTC), or that name an AI or editing program | Everything sent through a messaging app, or saved as a screenshot. The marks are gone |
| **Date** | A photo taken before the delivery | Files without a date, which is most of them |
| **Used before** | The same picture sent for another order, also after resizing or saving again | Cropped or turned pictures |
| **AI-picture detector** | Pictures that look AI-made. [An open model](https://huggingface.co/empiriolabsai/ai-image-detector) that runs on our own server | More than half of them, see below |
| **What it shows** | The wrong item, or no damage. A vision model answers four fixed questions | A good fake of the right item |
| **Code on paper** | Old, borrowed and ready-made pictures. The code is random and new for each case | Someone who edits the code into a fake |

What Saboot does with it:

1. **No doubt:** the photo counts and the call goes on.
2. **One doubt:** "एक काग़ज़ पर 472 लिखिए, उसे kettle के पास रखिए, और दोनों की साथ में फ़ोटो भेज दीजिए।"
3. **A doubt again:** a person decides. They see every reason, such as "taken on 2026-12-20, before the delivery on 2027-01-02".

Saboot never says "fake" and never refuses because of a photo. If the vision model does not answer, that is a doubt too, not a pass. A customer without a photo still gets a pickup, and the item is checked at the door.

## What we measured

**The detector alone,** on 124 real and 124 AI-made pictures from [OpenFakeTiny](https://huggingface.co/datasets/ComplexDataLab/OpenFakeTiny):

| It raises a doubt from 90% | AI pictures caught | Real photos doubted |
|---|---|---|
| Original files | 45 of 124 (36%) | 5 of 124 (4%) |
| Saved again, as a messaging app does | 41 of 124 (33%) | 4 of 124 (3%) |

This is far below what its makers report, and none of the 124 AI files still carried a mark. So the detector may only ask for a second photo. It may never decide.

**The whole check with the live vision model,** on 14 of these pictures, 7 real and 7 AI-made (29 December 2026):

| Test | Result |
|---|---|
| All 14 sent as "my broken kettle". None shows a kettle | All 14 doubted, each time because it is not a kettle |
| The detector alone on the same 14 | 0 of 7 AI pictures caught, 2 of 7 real ones doubted |
| The 7 real ones again, named correctly, with the code on paper pasted in | The code was read 7 of 7 times. 5 accepted. 2 would go to a person: the detector doubted both, and for one the model also did not recognise the item |

The first row is an easy test: a wrong item. It shows that the vision model does the work there, not the AI detector.

[FraudBench](https://arxiv.org/abs/2605.08820) found the same with other models: on fake damage, vision models missed most, and special detectors often doubted real damage.

**Not measured:** real photos of broken products, and AI pictures of the right broken product. We have neither set. That is the hardest case, and there the code on paper and the person matter most.

## Settings

| | |
|---|---|
| `GROQ_API_KEY` | The vision model. Free: about 3 photos a minute and 100 a day. After that every photo gets a doubt and ends with a person |
| `deploy/get_models.py` | Downloads the detector, 226 MB. Without it that check is skipped, and the record says nothing about it |
| `SABOOT_CALLERS`, `SABOOT_APP_ACCOUNT` | Which demo customer your own phone or calling app stands for ([PHONE.md](PHONE.md)) |

The picture is made small and saved again before it goes to the vision model, so the place and phone data in it stay on our server. The free service is for the demo, not for real customers' photos.

On the demo page, **Use a sample photo** skips the check and says so in the record. A real shop must remove it. **Try an AI-made sample** is checked like any photo.

Code: [callers.py](../saboot/core/callers.py), [photo.py](../saboot/agent/photo.py). Attacks tried against them: [test_callers.py](../tests/test_callers.py), [test_photo.py](../tests/test_photo.py).
