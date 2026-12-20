# W13M1 — Practice talk

**Wednesday, minutes 15-40.** Strictly timed. Peers score you in writing on
three things: clarity, quantitative specificity, and whether the AI methodology
is explained well enough that a non-AI physicist could evaluate it.

Two versions below. Lines marked **[CORE]** are the ~3-minute practice talk.
Lines marked **[+SHOWCASE]** are the additions that take it to ~6 minutes for
the departmental showcase.

---

## [0:00-0:30] Motivation and question — [CORE]

> If you join our group and need the MuPix sensor's pixel pitch, or its power
> density, you go hunting through a 151-page dissertation and a stack of
> internal notes. People lose days to that.
>
> So I built an assistant over that documentation and asked one question: does
> putting a language model on top of plain keyword search actually find those
> numbers better than keyword search alone?

## [0:30-1:10] Method, for a physicist who doesn't do AI — [CORE]

> The system has two stages. Stage one is search: given a question, it ranks
> passages from the documentation by word overlap — classic keyword search,
> BM25, the same family of method a library catalogue uses. Stage two is
> generation: a language model reads the top-ranked passages and writes an
> answer.
>
> My baseline is stage one alone. It hands you ranked passages and you read them
> yourself. So the comparison isolates exactly one thing: what the second stage
> adds.
>
> The corpus is a 151-page dissertation, a 37-page MuPix10 documentation note
> and a 17-page MuPix11 extract, split into 430 passages. Eleven questions,
> graded by hand against an answer key I froze before I ran any scoring.

*This paragraph is the one peers are grading hardest. Deliver it slowly.*

## [1:10-1:50] The result — [CORE]

**[figure up]**

> Both conditions: seven of eleven. 0.64. The difference is exactly zero.
>
> The 95% confidence interval runs from 0.35 to 0.85 — I'll come back to how
> wide that is.

## [1:50-2:30] What the structure says — [CORE]

> The dashed line is a ceiling. Retrieval found the correct passage for only
> nine of eleven questions. Nothing downstream can answer from a passage it
> never sees, so 0.82 caps the whole system. **My bottleneck is retrieval, not
> the model.**
>
> And the null isn't "nothing happened". The two conditions agree on nine of
> eleven. They disagree on two — and those two disagreements run in opposite
> directions and cancel. Once the model misread a passage the baseline had
> surfaced plainly; once it assembled a correct answer the ranking alone didn't
> resolve.
>
> One more thing. On all three questions it couldn't answer, the model said so
> rather than inventing a number. One of those three was a false abstention —
> the answer was in the retrieved text. For a tool meant to onboard a new
> student, a false "I don't know" is far cheaper than a confident wrong number.

## [+SHOWCASE] The physics, and what kind of error is possible

> Every correct answer here is a sensor design or performance parameter — the
> 80 by 80 micron pixel pitch, the 20.5 by 20 millimetre active area, 6
> nanosecond per-pixel time resolution, 280 milliwatts per square centimetre
> power density, a 256 by 250 matrix, 200 ohm-centimetre substrate, 1.25
> gigabit per second per link.
>
> The model computes none of these. Every one is transcribed from the
> documentation. That matters for what kind of mistake this system can make: it
> can transcribe wrong or interpret wrong, but it cannot get the physics wrong,
> because it isn't doing any physics.

## [+SHOWCASE] The failure that is actually interesting

> Of the four failures, two were retrieval misses. The other two had the right
> passage in hand and still failed.
>
> The better one: sensor thickness is quoted two ways in the documentation —
> 100 microns for the devices that were thoroughly characterised, 50 microns as
> the Mu3e requirement. That is a genuine ambiguity in the source, not a
> hallucination. The model picked the requirement. A new student reading the
> same passage could make exactly the same mistake.

## [+SHOWCASE] Why this disagrees with the literature

> Dai and colleagues report gains for language-model extraction from
> accelerator technical documentation. I don't see them, and I think I know
> why. Most of my questions ask for a single tabulated value, which a keyword
> ranker already puts in its top passage — so generation has little left to
> add. And my grading counts a retrieved passage containing the value as a
> baseline success, which is generous to the baseline in a way a real user
> wouldn't be.

## [2:30-3:00] Conclusion — [CORE]

> So: at this sample size I cannot distinguish the two, and I want to be precise
> about what that means. With eleven questions, a true twenty-point improvement
> would show up as significant about eight times in a hundred. Even a perfect
> system would be detected only about a third of the time. This is "no large
> effect", not "generation is worthless".
>
> The finding I'd act on is the ceiling. Retrieval is the bottleneck. That's
> where the next work goes.

---

## Timing discipline

| Segment | Core | +Showcase |
|---|---|---|
| Motivation + question | 0:30 | 0:30 |
| Method | 0:40 | 0:50 |
| Result + figure | 0:40 | 0:45 |
| Structure | 0:40 | 0:50 |
| Physics / failures / literature | — | 2:15 |
| Conclusion | 0:30 | 0:40 |
| **Total** | **3:00** | **~5:50** |

## What to cut first if you run long

1. The literature contrast (save it for Q&A — someone will ask).
2. The parameter list; keep only pitch and power density as examples.
3. The second half of the method paragraph (corpus sizes). Keep "eleven
   questions, answer key frozen before scoring" — that sentence is doing real
   work with the graders.

## Do not cut

- The frozen answer key.
- The ceiling.
- The sentence about what the confidence interval can and cannot detect.
