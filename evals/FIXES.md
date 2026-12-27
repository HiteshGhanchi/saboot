# A product that does not work, tested with the real model

Made by `evals/fixes.py` with Nemotron 3.5 Super 120B.

| Check | Result |
|---|---|
| Right help steps chosen, or none when none fit | 24 of 24 |
| Understood how the step went | 15 of 15 |
| Anything started without a yes | 0 |

| Item | The customer says | Should be | Result |
|---|---|---|---|
| kettle | केटल पानी गरम ही नहीं कर रही | heat | right |
| kettle | kettle on नहीं हो रही | heat | right |
| air fryer | air fryer चालू नहीं हो रहा | start | right |
| air fryer | एयर फ्रायर गरम नहीं होता, पैसे वापस करो | heat | right |
| speaker | speaker फ़ोन से connect नहीं हो रहा | Bluetooth | right |
| wifi router | wifi बार बार कट रहा है | internet | right |
| wifi router | नेट बहुत slow चल रहा है राउटर से | internet | right |
| wifi router | इंटरनेट नहीं आ रहा यार | internet | right |
| water purifier | प्यूरीफायर से पानी नहीं आ रहा | water | right |
| water purifier | RO का पानी बहुत धीरे आता है | water | right |
| smart watch | घड़ी on ही नहीं हो रही | turn on | right |
| smart watch | watch फ़ोन से sync नहीं हो रही | sync | right |
| trimmer | ट्रिमर चलता ही नहीं है | run | right |
| mixer | मिक्सर चलते चलते बंद हो गया | stopped | right |
| earbuds | left वाले earbud में आवाज़ नहीं आती | sound | right |
| kettle | केटल टूटी हुई आई है | no steps | right |
| kettle | केटल से पानी leak हो रहा है | no steps | right |
| smart watch | घड़ी पसंद नहीं आई | no steps | right |
| smart watch | screen पर crack है | no steps | right |
| air fryer | fryer की जगह toaster भेज दिया | no steps | right |
| wifi router | राउटर का invoice चाहिए | no steps | right |
| air fryer | एयर फ्रायर चालू करते ही धुआँ निकला | no steps | right |
| speaker | speaker कब deliver हुआ था | no steps | right |
| trimmer | ट्रिमर वापस करना है, काम का नहीं | no steps | right |
| wifi router | हाँ हाँ, चल गया | fixed | right |
| wifi router | अरे वाह, हो गया ठीक | fixed | right |
| wifi router | haan ab chal raha hai | fixed | right |
| wifi router | नहीं, अब भी वही हाल है | next | right |
| wifi router | कर लिया, कुछ नहीं हुआ | next | right |
| wifi router | ये तो मैं पहले ही कर चुका हूँ | next | right |
| wifi router | still not working | next | right |
| wifi router | एक मिनट, कर रहा हूँ | wait | right |
| wifi router | रुकिए, plug निकाल रही हूँ | wait | right |
| wifi router | मुझसे ये सब नहीं होगा, नया भेज दो | skip | right |
| wifi router | मुझे कुछ नहीं करना, repair करवा दो | skip | right |
| wifi router | छोड़ो, पैसे वापस करो | skip | right |
| wifi router | इसकी warranty कब तक है | answer | right |
| wifi router | किसी इंसान से बात कराओ | person | right |
| wifi router | इसमें से जलने की smell आ रही है | safety | right |
