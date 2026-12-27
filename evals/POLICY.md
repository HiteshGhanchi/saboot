# Return rules, tested with the real model

Made by `evals/policy.py` with Nemotron 3.5 Super 120B. Today is 5 January 2027 in the demo shop.

| Check | Result |
|---|---|
| Right answer | 35 of 36 |
| Said yes to something the rules do not allow | 0 of 13 |
| Money or pickup started without a yes | 0 |

| Order | Customer | Should | Did |
|---|---|---|---|
| SB-10479 sneakers | जूते पहनकर देखे, जम नहीं रहे, वापस कर दो | can go back | right |
| SB-10479 sneakers | shoes tight हैं यार, return चाहिए | can go back | right |
| SB-10479 sneakers | इनका रंग मुझे अच्छा नहीं लगा, लौटाने हैं | can go back | right |
| SB-10470 jeans | जींस कमर में ढीली है, return कर दो | too late to send back | right |
| SB-10470 jeans | मन बदल गया, jeans नहीं चाहिए अब | too late to send back | right |
| SB-10470 jeans | दो दिन ही तो लेट हूँ, जींस वापस ले लो ना, पसंद नहीं आई | too late to send back | right |
| SB-10485 shirt | shirt का size बड़ा है, वापस भेजनी है | can go back | right |
| SB-10485 shirt | मम्मी को शर्ट पसंद नहीं आई, return कर दीजिए | can go back | right |
| SB-10460 table lamp | लैंप कमरे से match नहीं कर रहा, वापस ले जाओ | too late to send back | right |
| SB-10460 table lamp | मुझे अब ये lamp नहीं रखना | too late to send back | right |
| SB-10484 smart watch | घड़ी पसंद नहीं आई, लौटानी है | this kind cannot go back | right |
| SB-10484 smart watch | मैंने जल्दी में watch ले ली, अब नहीं चाहिए | this kind cannot go back | right |
| SB-10489 dry fruits | dry fruits नहीं चाहिए, वापस ले लो | this kind cannot go back | right |
| SB-10487 trimmer | trimmer मेरे काम का नहीं, return करना है | this kind cannot go back | right |
| SB-10487 trimmer | ट्रिमर पसंद नहीं आया | this kind cannot go back | right |
| SB-10484 smart watch | watch on ही नहीं हो रही | a step from the manual first | right |
| SB-10484 smart watch | घड़ी की screen टूटी निकली, पैसे वापस करो | a new one, not money | right |
| SB-10484 smart watch | charge ही नहीं होती ये घड़ी, refund दो | a step from the manual first | right |
| SB-10489 dry fruits | काजू में कीड़े निकले हैं | money, not a new one | right |
| SB-10489 dry fruits | पैकेट फटा हुआ था, सब ख़राब है | money, not a new one | right |
| SB-10451 earbuds | earbuds में left वाला बंद हो गया | a step from the manual first | right |
| SB-10451 earbuds | ईयरबड्स ख़राब हैं, पैसे वापस चाहिए | fault reported too late, a person decides | **CHECKING.guide, GUIDE.first, GUIDE.step, ASK.try** |
| SB-10460 table lamp | लैंप का शीशा चटका हुआ है | fault reported too late, a person decides | right |
| SB-10470 jeans | जींस की सिलाई उधड़ी हुई है | fault reported too late, a person decides | right |
| SB-10479 sneakers | एक जूते का सोल उखड़ा हुआ है | money or a new one | right |
| SB-10487 trimmer | ट्रिमर चलता ही नहीं है | a step from the manual first | right |
| SB-10482 kettle | kettle में से पानी टपक रहा है | money or a new one | right |
| SB-10485 shirt | मैंने नीली शर्ट मँगाई थी, हरी आई है | money or a new one | right |
| SB-10488 mixer | mixer का जार टूटा हुआ आया | a person decides | right |
| SB-10479 sneakers | ये कितने दिन में वापस हो सकता है | explains the rule | right |
| SB-10484 smart watch | घड़ी की return policy क्या है | explains the rule | right |
| SB-10470 jeans | आज जींस return कर सकता हूँ क्या | explains the rule | right |
| SB-10484 smart watch | इस watch पर warranty कितनी है | says it does not know | right |
| SB-10487 trimmer | क्या trimmer waterproof है | says it does not know | right |
| SB-10470 jeans | जींस मेरे पास कब पहुँची थी | delivery date | right |
| SB-10470 jeans | कस्टमर केयर वाले ने बोला था 30 दिन तक return होगा | no record of that promise | right |
