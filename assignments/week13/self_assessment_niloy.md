# Self-assessment

N. R. Niloy · PHYS 7440 · Assignment 13

## Strongest result

The strongest thing I produced is not the assistant, it is the baseline I
measured it against.

I built a retrieval-augmented assistant over MuPix sensor documentation and then
asked whether the language model in it was doing any work. On eleven
hand-graded questions, BM25 retrieval alone and the full pipeline both scored
7/11 — an accuracy of 0.64, 95% Wilson interval [0.35, 0.85], difference 0.00.
Four repeat runs gave the same score every time, so the number is not a lucky
sample even though the generation step is not deterministic.

The null is more informative than it first looks. The two conditions disagree on
exactly two questions, in opposite directions, so they cancel: the model is
changing answers, not sitting idle. And the answer-bearing passage was retrieved
for only 9 of 11 questions, which caps any generation stage at 0.82 regardless
of how good the model is. Retrieval, not generation, is what bounds this system.

The reason I count this as the strongest result is that the comparison did not
exist in the literature I read. The closest published work on accelerator
technical documentation compares configurations of its own pipeline against one
another and never against keyword search. I had to build the baseline as a
second system, run it, and grade it by hand, which was roughly half the work of
the project and is the part I would defend hardest.

## Biggest methodological limitation

Eleven questions.

The confidence interval runs from 0.35 to 0.85. A real improvement of ten or
even twenty percentage points would have been invisible at this sample size, so
"no measurable difference" is a much weaker statement than "no difference." I
state this in the paper, but stating a limitation does not remove it.

The binding constraint was hand-grading. Every answer had to be checked against
the source documents by eye, for both conditions, and that is what held the set
to eleven. I knew the cost before I started and still did not budget for a
larger set.

A second limitation compounds it. My grading rule scores the baseline correct
when the key's value appears anywhere in the five passages it returns, even
though no answer has been composed. That is generous to the baseline, and it
means the comparison is not between a reader's experience of the two systems,
only between what information each makes available.

## One thing I would do differently

I would fix the question set and its size before running anything, and I would
size it from the comparison I intended to make rather than from how many
questions I felt like writing.

Concretely: decide up front that the point of the project is to detect whether
generation adds accuracy, work out how many questions that needs given
hand-grading at roughly five minutes per answer per condition, and either commit
to that number or narrow the claim before collecting any data. I did it the
other way round — built the system, wrote eleven questions, got a null, and only
then worked out what eleven questions could and could not show.

The temptation afterwards was to expand the set until something showed. I
decided against it, because choosing the sample size after seeing the result
would have made the second number worthless. That was the right call, but it
only came up because the first decision was made badly.
