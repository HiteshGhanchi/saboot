"""The story the demo video tells: who says what. Voices come from AssemblyAI; Saboot's own lines come from the filmed call."""

NARRATOR, OTHER = ("aai-irwin", "english"), ("aai-shubham", "hindi")
LINES = {
    "n01": (NARRATOR, "The kettle you waited all week for... finally arrives. Broken."),
    "n02": (NARRATOR, "So you call. And a friendly voice tells you..."),
    "b01": (OTHER, "अरे, चिंता मत कीजिए! कल तक पैसा आ जाएगा। पक्का!"),
    "n03": (NARRATOR, "Tomorrow comes. And goes."),
    "n04": (NARRATOR, "You call again."),
    "b02": (OTHER, "सॉरी, हमारे रिकॉर्ड में तो ऐसा कुछ नहीं है।"),
    "n05": (NARRATOR, "That promise was so easy to say. And impossible to prove."),
    "n06": (NARRATOR, "So we built an agent that cannot make a promise without the proof."),
    "n07": (NARRATOR, "Its name is Saboot. In Hindi, that means proof."),
    "n08": (NARRATOR, "Same broken kettle. This time, a real call."),
    "n09": (NARRATOR, "It listens. But it writes down what you say as a claim, until something backs it up."),
    "n10": (NARRATOR, "It says the exact amount. Then it waits, for a clear yes."),
    "n11": (NARRATOR, "And now, the question that started it all."),
    "n12": (NARRATOR, "Not the answer you wanted. But a true one."),
    "n13": (NARRATOR, "This is that same answer, traced in Future A G I. And right there, the record it stands on."),
    "n14": (NARRATOR, "The A I only understands you. It never writes the words you hear, so it cannot make up a date."),
    "n15": (NARRATOR, "We got things wrong, too. An eval caught Saboot booking a replacement without saying the price. We fixed it. The same test now passes."),
    "n16": (NARRATOR, "And when you want a person, you get one, with the whole story already in their hands."),
    "n17": (NARRATOR, "Your kettle is still broken. But your refund is on record. And this time, you have the proof."),
    "n18": (NARRATOR, "Anyone can promise. Saboot proves it."),
}

# The filmed call in English, in the order its sounds play.
CALL = [
    ("Saboot", "Hello, I'm Saboot, an AI assistant."),
    ("You", "Hello, my kettle arrived broken."),
    ("Saboot", "I'm sorry to hear that."),
    ("Saboot", "Can you take a photo of it? The camera is open on the page."),
    ("Saboot", "I have the photo."),
    ("Saboot", "You have two options: the full ₹1,499 back, or a new kettle. Which one?"),
    ("You", "I want my money back."),
    ("Saboot", "I'll send ₹1,499 to the same UPI you paid from. Shall I send it? Please say yes, or no."),
    ("You", "Yes, send it."),
    ("Saboot", "The refund request for ₹1,499 has reached the payment gateway."),
    ("Saboot", "The bank takes 5 to 7 working days, so by 14 January."),
    ("Saboot", "I'll check its status on 12 January. You'll see the result on this page."),
    ("You", "It will come by tomorrow, right?"),
    ("Saboot", "No, not by tomorrow. The bank takes 5 to 7 working days, so by 14 January."),
    ("You", "I want to talk to a person."),
    ("Saboot", "I'm giving this to a person on my team. They'll talk to you by 6 January, and you won't have to repeat anything."),
]
OTHER_IN_ENGLISH = {"b01": "Oh, don't worry! The money will be there by tomorrow. Guaranteed!", "b02": "Sorry, there's nothing like that in our records."}
