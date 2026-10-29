# Evaluation Protocol — MuPix Documentation Assistant

Nafis Rafat Niloy · PHYS 7440 · Assignment 8

## 1. What is being evaluated

The AI component is a retrieval-augmented question-answering assistant over the
technical documentation of the MuPix family of HV-MAPS silicon pixel sensors
(Mu3e experiment). Given a natural-language question, it retrieves passages from
an indexed corpus via an MCP server and answers from them.

The corpus is three documents, 205 pages, ingested into 430 chunks (385 prose,
45 table), each tagged with the sensor generation it describes:

| Document | Pages | Availability |
|---|---|---|
| H. Augustin, doctoral dissertation, Heidelberg 2021 | 151 | public |
| Mu3e Note 0052, MuPix10 Documentation, 2024 | 37 | collaboration-internal |
| MuPix11 spec-book extract, Nov 2024 | 17 | collaboration-internal |

## 2. Primary metric

**Wrong-generation rate**: the fraction of questions for which the top-ranked
retrieved passage is tagged with a sensor generation other than the one the
question names. Questions naming no generation are excluded rather than counted
as correct.

Units: dimensionless fraction, reported as a count out of 11.

This is the metric the project exists to move. The MuPix generations share most
of their geometry — MuPix10 and MuPix11 have identical 80x80 um pixels, 256x250
matrices and the same 84/86/86 submatrix split — so a specification drawn from
the wrong generation is numerically plausible and cannot be caught by inspection.
An answer of that kind is worse in use than an admitted failure, because the
person asking has no signal that anything went wrong.

## 3. Secondary metrics

**Exact-value accuracy**: the fraction of test questions whose answer matches the
reference answer in the frozen key, in value and in unit.

Units: dimensionless fraction, reported as a count out of 11.

A response counts as correct when the physical quantity and its value agree with
the key. A numerically correct value attached to the wrong quantity is incorrect —
this case occurs in the test set (q04, where the low-voltage supply is returned in
place of the substrate bias voltage).

**Retrieval hit rate**: the fraction of questions for which the gold chunk
recorded in the key appears in the top *k* retrieved chunks (*k* = 5). This
separates a retrieval failure from a reading failure: if the gold chunk was never
retrieved, the language model could not have answered correctly regardless of its
capability.

## 4. Baseline

**BM25 retrieval with no language model.** The same MCP server, the same index,
the same questions, the same *k*. The baseline returns the top-ranked chunks
verbatim; a question is scored correct for the baseline when the reference answer
appears in the returned text.

The baseline isolates the model's contribution. Both arms see identical retrieved
material, so any difference in accuracy is attributable to the model reading and
synthesising that material rather than to retrieval quality.

## 5. Test dataset

11 questions over the three corpus documents, each with a single value as its
answer, with reference answers and gold chunk identifiers, constructed for this
project and frozen before any scoring run.
Held in `answer_key.csv` in the submission repository
(https://github.com/nrafat/ai-physics-niloy, `assignments/week08/`).

No public benchmark is used. BEIR and similar retrieval benchmarks contain no
MuPix material, and the project's claim concerns this corpus specifically. The
cost of that choice is the small sample size addressed in §6.

Construction: candidate answers and source chunks were proposed by running the
questions through the pipeline, then reviewed by hand against the source PDFs.
Six proposed answers were corrected during review; one question was cut as too
broad to score and three as not scorable by value. The corrected key, not the pipeline output, is the reference.

Composition: 10 single-value lookups within one sensor generation and 1
cross-generation comparison. Three questions (q04, q10, q11) are known at freeze
time to be answered incorrectly by the current system and are retained
deliberately.

Scope, stated openly: the set covers questions whose answer is a specific value.
Four explanatory questions were written and then cut during review, because their
answers are sentences and scoring a sentence by string match is not defensible
while hand-scoring would make the result depend on the author's judgement. The
consequence is that this protocol measures value lookup, not explanation, and a
later claim about explanatory performance would need a different instrument.

Page numbers for the dissertation are PDF page numbers; printed page numbers are
12 lower. The MuPix10 note's PDF and printed numbering agree.

## 6. Success threshold

**The system must answer at least 4 more questions correctly than the BM25-only
baseline, on the same 11 questions.**

Justification: with 11 questions the standard error on a proportion is
approximately ±15 percentage points, so an absolute threshold such as "80%
accuracy" would assert a precision the sample cannot support, and a difference of
one or two questions between arms is indistinguishable from noise. A margin of 4
questions is approximately 36 percentage points, which exceeds the combined
uncertainty of the two arms and is therefore a difference that can be claimed.

For reference, absolute accuracy will also be reported as a count out of 11 with
its uncertainty stated — but the threshold above is the
criterion.

A secondary criterion applies to the domain-specific metric: **the
wrong-generation rate must not exceed 1 of 11.** A wrong-generation answer in this
corpus is a correct-looking specification attributed to the wrong sensor, which is
worse in use than an admitted failure to answer, because it is not detectable by
the person asking.

## 7. Known limitations at freeze time

- The sample is small and the uncertainty is stated rather than reduced.
- The wrong-generation metric depends on the `sensor_generation` tag applied
  during ingestion, so it measures tagging quality as well as ranking quality. At
  least one chunk (id 368) carries a tag inconsistent with its source document.
  Auditing the tags across the index is the first task of Week 9; until that is
  done, a wrong-generation count should be read as an upper bound.
- The set measures value lookup only. Explanatory questions were cut rather than
  hand-scored, so nothing here supports a claim about explanation quality.
- One cut question (on timestamp assignment) had two halves whose answers lie in
  different chunks. Single-pass retrieval cannot satisfy such a question in full;
  this remains a known limitation of the architecture even though it is no longer
  measured.

