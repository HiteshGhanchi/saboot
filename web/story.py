"""The story the demo video tells: who says what, and the English captions. The narrator speaks English, the calls are in Hinglish.

A line may be cut into parts with "|", one caption for each. Saboot's own lines come from the filmed calls."""

LINES = {
    "n04": "This is Saboot. It means proof.| A support agent that never says what it can't prove.",
    "h1": "How did it know that?",
    "h2": "First, speech becomes text.",
    "h3": "An open AI model reads it, and fills in a small form.| He doesn't like it. That's all the model decides.",
    "h4": "Then plain code takes over.| It reads the order from the database. Jeans, delivered on 24 December.",
    "h5": "It opens the policy. Clothes, ten days.| So the last day was 3 January, and today is the fifth.",
    "h6": "The answer is no.| And Saboot can't say a fact without the record behind it.",
    "p1": "The policy is one file, with a line for each kind of product.| A faulty watch gets a new one, within seven days.| Food can't come back just because you don't like it.",
    "n08": "Same policy, another customer.| Two days left.",
    "n10": "And when no record has the answer?",
    "n12": "The team adds the answer, but writes two years by mistake.",
    "n13": "Future AGI checked it against the warranty card, and stopped it.",
    "n14": "The right answer passed, and the team approved it.",
    "n15": "Same question, next call.",
    "n16": "So people teach it, and Future AGI checks.",
    "n17": "Every step is recorded in Future AGI,| down to the dates it checked.",
    "n18": "Future AGI's tests also improved Saboot.| It asked for a yes without saying the amount, so the test failed.| We fixed it, and the same test passed.",
    "n19": "The same agent can answer phone calls, too.",
    "n20": "Anyone can promise. Saboot proves it.",
}

# The filmed calls in English, in the order their sounds play.
FILMED = {
    "late": [("Saboot", "Hello, I'm Saboot, an AI assistant. This call is recorded. Tell me, what's wrong?"), ("You", "I don't like these jeans. I want to return them."),
             ("Saboot", "One minute, I'll check your order and our policy and tell you."),
             ("Saboot", "I've checked. The jeans were delivered on 24 December, and the policy is 10 days, so until 3 January.| Today is 5 January, so a return is not possible.| If you like, I can connect you to a person."),
             ("You", "I'm only two days late. Please do it."), ("Saboot", "I understand, but the last day was 3 January, so I can't say yes.| If you want to ask a person, just say so.")],
    "intime": [("Saboot", ""), ("You", "My shoes are too tight. I want to return them."), ("Saboot", "One minute, I'll check your order and our policy and tell you."),
               ("Saboot", "I've checked. The sneakers were delivered on 28 December, and the policy is 10 days, so until 7 January. A return is possible."),
               ("Saboot", "Shall I request a pickup for the sneakers? You get ₹1,799 after they come back and are checked. Say yes, or no."), ("You", "Yes, do it."), ("Saboot", "The pickup request is booked. The team will tell you the pickup time by 7 January.")],
    "ask": [("Saboot", ""), ("You", "How long is the warranty on this watch?"), ("Saboot", "I don't have a sure answer to that, so I won't guess. I've written your question down for the team.")],
    "again": [("Saboot", ""), ("You", "How many years is the guarantee on my watch?"), ("Saboot", "The watch has a 1-year company warranty from the day of delivery.")],
}
