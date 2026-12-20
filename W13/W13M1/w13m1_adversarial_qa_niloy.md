# W13M1 — Adversarial Q&A preparation

**Wednesday, minutes 40-55.** Instructor and classmates play a skeptical
departmental audience. Named attack lines: **baselines, hallucination risk,
uncertainty, reproducibility.**

Guiding question 3 asks you to arrive already knowing which question would most
expose a weakness. Lead with it if invited to.

---

## Your own worst question

> **"Your evaluation can't distinguish your system from the baseline, and it
> also can't distinguish it from one that's twenty points better. So what has
> it actually measured?"**

This is the sharpest thing anyone can say about the project, so say it first.

**Answer:**
> It has measured two things that don't depend on the comparison. First, the
> retrieval ceiling: 9 of 11, which localises the bottleneck and tells me where
> the next work goes. Second, the behaviour under failure: the system abstained
> rather than fabricating on every question it couldn't answer. The accuracy
> comparison is the underpowered part, and I'd rather say that than dress it up.

Saying this yourself converts your biggest vulnerability into evidence of
judgement. It also takes the question away from whoever was about to ask it.

---

## Baselines

**"A retrieved passage that contains the value counts as a baseline success.
Isn't that a different task from answering the question?"**
> Yes, and it's deliberately generous to the baseline. A user-facing metric —
> did you get an answer, or did you get a passage to read — would favour my
> system. I report the comparison that makes my system look worse, because the
> generous version is the one I can defend.

**"Why BM25 and not a dense-retrieval baseline?"**
> BM25 is the standard lexical baseline and the honest floor for "what if you
> just searched." A dense or hybrid retriever is the obvious next comparison
> and it isn't in this evaluation. Given the ceiling result, it's also the
> comparison most likely to move the number.

**"What about a human with Ctrl-F?"**
> Not measured. It's the baseline a new group member actually uses, so it's the
> most relevant one missing. I'd want it before claiming the tool saves time.

---

## Hallucination risk

**"How do you know it isn't inventing numbers?"**
> On these eleven it never fabricated a value. On all three it couldn't answer,
> it declined explicitly. But n = 11 — I cannot put a bound on a fabrication
> rate from that, and I won't pretend otherwise. What I can say is that the
> quantities here are transcribed, not computed, so the failure mode available
> to it is misreading a source, not miscalculating physics.

**"One of those abstentions was wrong. Isn't that a failure you're dressing up
as a feature?"**
> It is a failure — it costs accuracy and I count it in the four. The claim is
> narrower than it sounds: given that it's going to fail, the false "I don't
> know" is the cheaper failure for onboarding, where a confident wrong number
> propagates into someone's analysis. I'm not claiming the abstention was
> correct.

**"What happens on a question your documentation doesn't cover at all?"**
> Not systematically tested. Two of the three abstentions were retrieval
> misses, so the behaviour looked right there, but I have no out-of-scope test
> set. That's a gap.

---

## Uncertainty

**"Your error bars overlap completely. What can you conclude?"**
> Only the absence of a large effect. Concretely: with n = 11, a true
> twenty-point improvement would reach significance about 8% of the time, and a
> perfect system about 36% of the time. My evaluation would miss a real
> improvement far more often than it would find one.

**"Why Wilson intervals?"**
> Binomial proportion at small n. A normal approximation runs outside [0,1] at
> these counts, which is nonsense for a fraction.

**"You show two independent intervals, but the conditions share the same
questions. Shouldn't the comparison be paired?"**
> *(This one is technically sharp — be ready, and concede it cleanly.)*
> Yes. The right test for the difference is McNemar on the discordant pairs:
> 9 agreements, 2 disagreements, one in each direction, exact p = 1.0. The
> paired framing is the correct one and I should state it that way in the
> paper. The two Wilson intervals describe each arm, not the difference between
> them.

**"Isn't 11 questions just too few to publish anything?"**
> For the accuracy comparison, effectively yes, and I say so. For the ceiling
> result it's adequate — that's a property of retrieval measured directly, not
> a difference between two noisy arms.

---

## Reproducibility — your most exposed flank

These are real defects you found in your own audit. The determinism one is now
answered with a measurement rather than a concession. For the rest: decide
before Wednesday whether you **fix** them or **own** them. Owning them is
survivable; being caught by them is not.

**"Can I regenerate your figure?"**
> Not with `make reproduce` as it stands. That target runs the Week 9 pipeline
> and the notebook; the script that writes the paper's figure isn't in it. I
> found that in my own audit and it's logged.

**"Was your evaluation run deterministic?"** *(now a strength — lead with it)*
> No, and it cannot be. The client library exposes no temperature parameter at
> any version I tested, so deterministic sampling can't be requested through
> this interface at all. Rather than assume reproducibility, I measured it: I
> re-ran the full question set three more times and compared every answer with
> the graded run. The wording varies constantly — only 11 of 33 repeat answers
> reproduced verbatim — but every answer returned the same extracted value and
> the same correct/incorrect mark. 7 of 11 in all four runs. The accuracy is
> stable under resampling even though the generation step isn't deterministic.

**"So your failures might just be unlucky samples?"**
> No, and that's the useful part of the repeat runs. The thickness ambiguity —
> where the documentation quotes 100 microns for the characterised devices and
> 50 microns as the Mu3e requirement — resolved to the requirement value in
> every single run. That failure is systematic, a consequence of a real
> ambiguity in the source, not a sampling artefact. A new student reading the
> same passage could make the same mistake.

**"Why didn't you just pin a seed?"**
> There's no seed to pin on a hosted model, and no sampling parameter exposed.
> The Week 12 evaluation path also pins no seed for its own non-model
> randomness, which is why that item in my self-audit is still PARTIAL rather
> than PASS. A measured absence of variation over four runs is weaker evidence
> than a pinned configuration would be, and I say so in the audit.

**"Does regenerating the figure cost money?"**
> Yes — it makes live API calls. That's documented now but it wasn't in the
> README at the time of the audit.

**"Where does your architecture diagram come from?"**
> It's a committed image with no generating script. It's on my list.

**"Your `.env.example` — is it complete?"**
> No. It lists three variables; the code reads six. One-minute fix.

---

## Rules for the room

- **Concede fast and precisely.** "Yes, that's a real limitation, here's its
  size" beats any defence. The audience is testing judgement, not armour.
- **Never say "that's a good question."** It reads as buying time.
- **Distinguish "I didn't measure that" from "that doesn't matter."** The first
  is honest; the second is a claim you can't support.
- **If you don't know, say so and name what would settle it.** "I'd need an
  out-of-scope test set to answer that" is a complete answer.
- **Don't let anyone talk you into overclaiming to defend yourself.** The
  temptation under pressure is to say the model "helped in some cases." Your
  data says two changes of opposite sign. Say that instead.

---

## Fix list, highest value first

1. ~~Re-run the evaluation at temperature 0~~ — **done differently, and done.**
   The parameter doesn't exist; variation was measured instead and committed as
   `repeat_check_niloy.py` / `repeat_runs_niloy.csv` (commit `fba90bc`).
2. Add the three missing variables to `.env.example`. One minute, and it's a
   second improvement commit for Assignment 12.
3. Add the figure script to `make reproduce`, or document in the README why it
   is deliberately excluded and what it costs to run. Third commit.
4. The architecture diagram still has no generating script. Lowest priority of
   the four, but it's the one that would read worst if a reviewer went looking.
