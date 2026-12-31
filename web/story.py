"""The story the demo video tells: who says what, and the English captions. The narrator speaks English, the calls are in Hinglish.

A line may be cut into parts with "|", one caption for each. Saboot's own lines come from the filmed calls."""

LINES = {
    "01": "You call support. They say, your money will come by tomorrow.| It never does. Nobody had checked.",
    "02": "This is Saboot. It means proof.| A Hindi and English voice agent that says only what it can prove.",
    "03": "First, who is calling? On the website, your signed-in account.| On the phone, your number must match one account.",
    "04": "It never asks for an OTP,| and never talks about somebody else's order.",
    "05": "The AI model only fills in this small form.| Plain code reads the order, checks the policy, and decides.",
    "06": "Before money moves, two separate checks must hear a yes.",
    "07": "Not a clear yes? Nothing is sent.| It asks again, and gives you a button.",
    "08": "Most agents would say yes, just to be nice.",
    "09": "Now watch it learn. A caller asks about the warranty.| No record has it, so it says, I don't know.",
    "10": "The question goes to our team.| A teammate writes two years, by mistake.",
    "11": "Future AGI compares it with the warranty card, which says one year.| So it gets blocked.",
    "12": "Corrected, checked again, and approved by a person.| The next caller gets the right answer.",
    "13": "Future AGI does five jobs here.| One, it traces every turn, from what you said to the record we read.",
    "14": "Two, six evaluations score our calls, for hallucination, consent, language and more.| We tested the main judges first, with known lies.",
    "15": "Three, the failed ones tell us what to fix.| We once asked for a yes without saying the amount. Now that test passes.",
    "16": "Four, as you just saw, it blocks wrong answers before any customer hears them.",
    "17": "Five, when payments failed on our live server, its alert stopped every refund within two minutes.| Only a person can start them again.",
    "18": "We also built a training environment for support agents.| Two callers say the same words. One hidden fact is different.| You must get both right.",
    "19": "We beat it ourselves with a cheat.| So we fixed the scoring, and now that cheat almost never passes.",
    "20": "The model alone wins ten pairs out of forty-eight, and sends six wrong refunds.| Inside Saboot, it wins them all.",
    "21": "With sentences it had never met, it was too careful, and did not pass.| But still, no wrong refund.",
    "22": "A two-minute call costs about three rupees, by our estimate.",
    "23": "Anyone can promise. Saboot proves it.",
}

# The filmed calls in English: (call, which sound in it).
HEARD = {
    ("kettle", 1): "Hello, my kettle came broken.",
    ("kettle", 9): "I'll send ₹1,499 to the same UPI you paid from. Shall I?",
    ("kettle", 10): "Hmm, okay…",
    ("kettle", 11): "I didn't get a clear yes, so I'm asking again.",
    ("kettle", 16): "It will come by tomorrow, right?",
    ("kettle", 17): "No, not by tomorrow. The bank takes five to seven working days,| so by 14 January.",
    ("ask", 1): "How long is the warranty on this watch?",
    ("ask", 2): "I don't have a sure answer to that, so I won't guess.",
    ("again", 1): "How many years is the guarantee on my watch?",
    ("again", 2): "The watch has a 1-year company warranty from the day of delivery.",
}


def tell(say, word, scene, slide, photo, show, hold, look, tag, hear, pause, mark, long, m, now, wait):
    """What is seen while each line is heard."""
    WHOLE, PHONE, CHECKS, BOTH = (800, 450, 1.), (629, 478, 1.5), (1180, 540, 1.5), (960, 490, 1.32)
    # 1. The problem
    scene("still"); slide("The problem", 1); say("01", .4); slide("The problem", 2, word("01", "It never"))
    slide("Title", 0, now() + .2); say("02", .35)
    # 2. One call
    slide("Who is calling", 0, now() + .15); say("03"); slide("Who is calling", 1, word("03", "On the website")); slide("Who is calling", 2, word("03", "On the phone")); tag("Phone calls: tested with an imitation of the phone line", 2.4, word("03", "On the phone"))
    slide("Who is calling", 4, now() + .1); say("04", .2)
    scene("film"); tag("Real call, waits left out. The customer is a computer voice", 5); look(*WHOLE); show("kettle", .4); look(*PHONE, at=.9); hear("kettle", 1, 1.); hold()
    show("kettle", mark("kettle", "  ->") - 15.2); look(*CHECKS, at=.5); say("05", .2)
    look(*PHONE, at=.3); hear("kettle", 9, .3, pause("kettle", 9, 6.5)); hold(); scene("still"); slide("Money", 1); say("06", .1)
    scene("film"); hear("kettle", 10, .3); hear("kettle", 11, .4); show("kettle", mark("kettle", "YES") + 1.4); look(*BOTH, at=.4); say("07", .15); wait(.3)
    look(*PHONE, at=.2); hear("kettle", 16, .3); hold(); say("08", .15); hear("kettle", 17, .25); hold()
    # 3. It learns
    scene("film"); show("ask", 1.); look(*WHOLE); say("09", .1); look(*PHONE, at=.2); hear("ask", 1, .3); hear("ask", 2, .3, pause("ask", 2, 2.)); hold()
    scene("film"); T = lambda w: mark("teach", w)
    look(800, 420, 1.3); a, b = T("write 0") - .8, T("check 0") - 1.3; show("teach", a, (b - a) / (long["10"] + .2)); tag("Our console. This mistake is typed on purpose", 4.4); say("10", .1)
    look(800, 250, 1.6); a, b = T("check 0"), T("verdict 0"); show("teach", a, (b - a) / 1.3); show("teach", T("verdict 0") + 3.2, 0, at=now() + 1.3); look(800, 330, 1.7, at=1.9); say("11", .3); tag("conversation_hallucination, a Future AGI eval", 4.2, m["11"] + 1.1); wait(.4)
    look(800, 300, 1.4, at=.3); a, b, c, d = T("write 1"), T("check 1"), T("verdict 1") + .3, T("approved") + 1.5; half = long["12"] * .5; show("teach", a, (b - a) / half); show("teach", c, (d - c) / (long["12"] + .2 - half), at=now() + half); say("12", .2)
    look(*WHOLE); show("again", 1.2); wait(.3); look(*PHONE, at=.3); hear("again", 1, .5); hear("again", 2, .3); hold()
    # 4. Future AGI
    scene("still"); slide("Architecture", 5); say("13", .2); photo("docs/images/trace-refund.jpg", word("13", "One, it")); photo("docs/images/trace-evidence.jpg", word("13", "to the record"))
    slide("Future AGI: score", 2, now() + .15); say("14"); slide("Future AGI: score", 1, word("14", "We tested")); slide("Future AGI: score", 3, word("14", "with known") + 1.6)
    slide("Future AGI: fix", 0, now() + .15); say("15"); slide("Future AGI: fix", 1, word("15", "We once")); slide("Future AGI: fix", 2, word("15", "Now that"))
    slide("It learns", 3, now() + .15); say("16")
    slide("Future AGI: stop", 1, now() + .15); say("17"); slide("Future AGI: stop", 2, word("17", "its alert")); slide("Future AGI: stop", 3, word("17", "Only a person"))
    # 5. The exam and the honest results
    slide("The refund desk", 0, now() + .15); say("18"); slide("The refund desk", 1, word("18", "One hidden"))
    scene("film"); m["exam"] = now(); a, b = mark("exam", "play") - .5, mark("exam", "verdict") + 1.5; look(800, 450, 1.); show("exam", a, (b - a) / 3.2); tag("The exam page. This agent always pays", 3); wait(5.)
    scene("still"); slide("We beat our own exam", 2); say("19", .1); slide("We beat our own exam", 3, word("19", "So we")); slide("We beat our own exam", 5, word("19", "now that"))
    slide("Results", 1, now() + .15); say("20"); slide("Results", 2, word("20", "Inside"))
    slide("Results", 4, now() + .15); say("21"); slide("Results", 5, word("21", "But still"))
    slide("Cost", 2, now() + .15); say("22")
    scene("end"); slide("Close", 0); say("23", .3); slide("Close", 1, word("23", "Saboot")); wait(4.)
