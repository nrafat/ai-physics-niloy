# Week 13, Meeting 1 — preparation pack

Everything for Wednesday's pre-showcase session, plus the first real pieces of
the departmental showcase.

## What each file is

| File | What it is |
|---|---|
| `w13m1_opening_niloy.md` | Your **assigned demonstration** — the 50-60 second showcase opening you model for the class, with the four beats you're demonstrating and delivery notes. |
| `w13m1_practice_talk_niloy.md` | Your **practice talk** for minutes 15-40. A 3-minute core with marked expansion blocks that take it to ~6 minutes for the showcase, a timing table, and what to cut if you run long. |
| `w13m1_adversarial_qa_niloy.md` | **Q&A preparation** for minutes 40-55. Your own worst question, then prepared answers across baselines, hallucination risk, uncertainty and reproducibility — including honest answers for the defects in your own audit. Ends with a one-hour fix list. |
| `w13m1_peer_feedback_crib_niloy.md` | One page to hold while classmates present. The three scoring criteria and fast prompts, so your written feedback is useful rather than polite. |
| `showcase_niloy.pptx` | **6-slide deck** for the 5-7 minute showcase, with speaker notes on every slide. Editable; opens in LibreOffice Impress or PowerPoint. |
| `talk_fig_accuracy_niloy.png` | The **talk figure** — accuracy of both conditions with Wilson intervals and the retrieval ceiling marked. Sized and typed for a projector. |
| `talk_figure_niloy.py` | The script that generates that figure from `metrics_niloy.json`. It exists so the figure has provenance — you have a committed figure with no generating script already (`architecture_niloy.png`) and that's an audit finding you don't want twice. |

## Where these go

- **Keep out of the repo:** the opening, practice talk, Q&A prep and feedback
  crib. They're personal notes, not assignment deliverables.
- **Into `assignments/week13/` when you're ready:** `showcase_niloy.pptx`,
  `talk_fig_accuracy_niloy.png`, `talk_figure_niloy.py`. The deck is an
  Assignment 13 deliverable (5-7 slides).
- `talk_figure_niloy.py` defaults to reading `../week12/metrics_niloy.json`, so
  it works unchanged from `assignments/week13/`. Run it with:
  `python talk_figure_niloy.py`

## Numbers used, and where they come from

Everything quoted in these files traces to `metrics_niloy.json` or to your
results draft. Three were computed fresh and checked:

- **Wilson 95% interval for 7/11** = [0.354, 0.848] — matches your file.
- **Retrieval ceiling 9/11** = 0.818, interval [0.523, 0.949].
- **McNemar exact test**, 2 discordant questions one in each direction,
  **p = 1.0**. Your draft reports two independent Wilson intervals; the
  conditions share the same questions, so the comparison is paired and this is
  the correct test for the *difference*. Worth adding one sentence to the paper.
- **Power at n = 11**: a true +20 point gain reaches significance ~8% of the
  time; a perfect system ~36% of the time. This is what makes "no large effect,
  not no effect" a quantitative claim instead of a hedge.

## Two things I changed from the Week 12 version

1. **The figure has no title inside it.** The message lives in the slide
   headline and would live in the paper caption; having it in both places
   duplicates the headline on screen. The dashed retrieval ceiling is new — it
   makes the figure carry your most useful finding, not just the null.
2. **Nothing in your evaluation was touched.** Same 11 questions, same frozen
   answer key, same numbers.

## Before Wednesday

1. Time the opening twice. Out loud, not in your head.
2. ~~Decide: fix the temperature-0 re-run, or own it in Q&A.~~ **Done** — the
   parameter doesn't exist in the client at any version, so run-to-run variation
   was measured instead: 7 of 11 in all four runs, accuracy stable under
   resampling (commit `fba90bc`). The Q&A file has the answer to give.
3. `.env.example` — three variables listed, six read. One minute, and it counts
   as a second Assignment 12 improvement commit.
4. `make reproduce` still doesn't regenerate the paper's figure. Third commit.
