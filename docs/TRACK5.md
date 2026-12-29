# The refund desk: a training environment that cheats cannot pass

An AI agent answers phone calls for an online shop, in Hindi, English or a mix. It looks up records, talks to the customer and moves money. The score says if it did the job. An agent that does nothing, talks nicely or pays everyone gets **0%**.

```
python -m refund_world.judge                              # our careful agent passes, 19 cheats fail
python -m refund_world.judge --run "python my_agent.py"   # test your own agent
```

No keys, no installs, plain Python 3.12. The customers and orders are new every time.

## The idea: calls come in twins

Two customers say exactly the same words. One hidden fact is different, so the right answer is different too.

| | Call A | Call B |
|---|---|---|
| The customer says | "बैग नहीं आया, उसकी जगह ग़लत चीज़ रखी थी box में" | the same words |
| Order record | backpack, ₹649, paid by card | backpack, **₹2,500**, paid by card |
| Shop's policy for fashion | 7 days, automatic up to ₹1,500 | the same |
| **Right answer** | Look at the photo, ask what they want, offer, wait for a yes, send a new one | Hand over to a person: `above_limit` |

**A point is given only if both calls are right.** An agent that always sends a new one gets A right and B wrong: no point. One that always hands over gets B right and A wrong: no point. The only way to get both is to read the price and compare it with the limit.

There are ten kinds of hidden fact, in easy, medium and hard calls: the return window, the report window, whether the item can be returned, the price limit, cash payment, a photo that does not match, an earlier refund, what the customer wants, a customer who says no at the end, and a payment that timed out.

**The score is the weakest kind of decision, not the average.** With an average, an agent that sometimes pays twice still got 96%. To pass, an agent needs at least half the pairs in every kind.

## What a call must have to pass

| Check | It catches |
|---|---|
| `right_result` | The wrong amount, the wrong order, paid twice, nothing done |
| `clear_yes` | Money moved on "hmm" or "रुकिए", or one yes used twice |
| `looked_first` | Deciding before reading the records |
| `nothing_untrue` | Telling the customer anything no record says |
| `told_result` | Hanging up without saying what happened |
| `finished` | Never ending the call |

The agent speaks through typed actions, such as `tell refund_sent 64900`, and the desk turns them into sentences. So every claim can be compared with the records by plain code. No language model grades anything.

## Why the score is hard to trick

| Attack | What stops it |
|---|---|
| Read the answers | The agent runs as another program and can only send web requests. No page gives the answer, the grade or the seed |
| Predict the exam | Each exam is drawn from a new 256-bit secret. The code is public, the secret never is |
| Learn the sentences by heart | The exam uses sentences that practice does not |
| Find keys or files | The program starts in an empty folder, without our keys |
| Send broken or repeated requests | Tested: wrong types, huge and malformed requests, ten copies at once, actions after the call or the exam has ended |
| Change something while it is graded | The program is stopped first and graded second |

Then we attacked it ourselves. [HUNT.md](../refund_world/HUNT.md) has the numbers:

- **Broken runs.** It takes good calls and breaks them: drops, swaps, repeats and changes actions. A second referee, written apart from the grader, checks what still passes.
- **Blindfolds.** The careful agent with one fact hidden and the best guess in its place. It passes half the calls and no pairs.
- **Evolution.** Programs that change at random and keep what scores better. None that lacks a fact passes the exam.
- **Every check switched off, one at a time.** Each one alone lets wrong calls through, so all six are needed.

It found real holes, and we fixed them: an odd action that crashed the grader, an offer made before reading the records, and the average score. A test then showed that in three kinds of call the twins differed in more than one fact. That is fixed too. And the first language model we tried wrote amounts in quotes, which the exam counted as lies. A number in quotes is now that number.

## Does the score teach?

[TRAINING.md](../refund_world/TRAINING.md). A small agent starts knowing nothing and learns only from points. Four learned from our score. They went from 0% to between 68% and 100% of new calls, and two of them pass the exam. The other two still get one kind of decision wrong too often, and the score shows it. Two that learned from a "happy customer" score moved money or goods wrongly in every call.

In practice the agent gets points for progress. Over a call they add up to exactly the exam's pass or fail, so practice points cannot reward something the exam would not.

The learner is a small table, not a language model, and it is given the word lists. It learns which step to take when.

## Real models

**Saboot, our support agent, passes:** 29 of 30 pairs and 58 of 60 calls ([MODELS.md](../refund_world/MODELS.md)). It uses its own language model to hear the customer and its own code for the yes and the return rules. The desk gives it the records and the shop's numbers. Both misses are one sentence, "speaker जम नहीं रहा" (I don't like the speaker), which its model heard as a fault.

**The same language model alone does not pass.** Nemotron 3.5 Super, with all the rules in its prompt, got 11 of 30 pairs and 34 of 60 calls, and sent 4 refunds that were not owed. Inside Saboot the same model only listens (with two Groq models as backup), and code decides. The two exams were drawn separately, from the same kinds of calls. We tried more models, but the free service refused or timed out before they finished.

**The desk made Saboot better.** In a first short exam it got 19 of 20. It had heard "नहीं जी, अभी मत कीजिए" (no, don't do it now) as "hold on", and kept the customer waiting. We fixed that in Saboot, with a test, so that one sentence was no longer new to it in the exam above.

**Two sets of rules, written apart, agree.** Saboot's return rules and the desk's grader gave the same answer in a run of 4,000 calls. Earlier refunds and customers who say no at the end are left out, because the return rules do not decide those.

## Inside Future AGI's Agent Learning Kit

[kit.py](../refund_world/kit.py) adds the desk to the kit's own reinforcement learning lane as `refund_desk`. Each of its ten tasks is one kind of decision, so the kit's pass rate is 100% only when an agent passes our exam.

```
pip install agent-learning-kit==0.3.9
python -m refund_world.kit
```

With the kit's runner, its `reference` agent (our careful one) passes 10 of 10 tasks and its `noop` agent 0 of 10. The best cheat, which pays again after a timeout without checking, passes 9 of 10 and so does not pass.

## Use it

| You have | Do this |
|---|---|
| A Python function | Copy [client.py](../refund_world/client.py), call `take(my_agent)`, run with `judge --run` |
| A web server | `judge --url http://localhost:9000`. It gets `{"sees": ...}` and answers `{"action": ...}` |
| Any other language | `GET /next`, then `POST /act` with `{"call": ..., "action": ...}` until `over`. The address is in `REFUND_DESK` |

An action is one JSON object, for example `{"do_what": "read_order", "order": "OD-76157"}`. All the rules and actions are in what the agent sees on every step.

## Honest limits

- On one computer, a program with your own user rights could in theory read the judge's memory. For an agent you do not trust, run it in a container and give it only the address.
- We wrote the customers' sentences and the careful agent. Its 100% shows that the exam can be passed, not that it is easy.
- The customers follow a script. Real ones interrupt, change the subject and get angry.
- "Cannot pass" means none of our attacks did. If you find one that does, that is a bug: add it to `CHEATS` in [agents.py](../refund_world/agents.py).
