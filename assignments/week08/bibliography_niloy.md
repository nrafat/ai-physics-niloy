# Annotated Bibliography

Nafis Rafat Niloy · PHYS 7440 · Assignment 8

Three papers on evaluating retrieval-augmented question answering over technical
documentation. Each annotation covers the AI method, the evaluation approach, an
adequacy judgement, and the specific technique adapted for the MuPix documentation
assistant.

---

## 1. RAG-EDA and the ORD-QA benchmark

Pu, Y., He, Z., Qiu, T., Wu, H., and Yu, B. (2024). *Customized Retrieval Augmented
Generation and Benchmarking for EDA Tool Documentation QA*. arXiv:2407.15353.
https://arxiv.org/abs/2407.15353

**Annotation.** The authors build a retrieval-augmented question-answering flow over the documentation of OpenROAD, an RTL-to-GDSII design platform, combining lexical and semantic retrieval with reranking and a fine-tuned generator. Evaluation uses ORD-QA, a benchmark of 90 hand-written question-answer pairs over that documentation, released publicly. The evaluation is adequate and is the closest published analogue to this project: it establishes that a small, expert-authored question set is an accepted basis for documentation QA when no public benchmark covers the corpus. Its weakness is sample size — 90 questions across a large documentation set leaves wide confidence intervals, and no uncertainty is reported on the accuracy figures. I will adapt their lexical-versus-semantic comparison: my server uses BM25 only, so I will report lexical-only accuracy as the baseline, giving any later dense-retrieval addition a documented floor to beat rather than an assumed benefit. I will also state the uncertainty they omit.
*(146 words)*

---

## 2. VersionRAG

Huwiler, D., Stockinger, K., and Fürst, J. (2025). *VersionRAG: Version-Aware
Retrieval-Augmented Generation for Evolving Documents*. arXiv:2510.08109.
Zurich University of Applied Sciences.
https://arxiv.org/abs/2510.08109

**Annotation.** VersionRAG retrieves over documents existing in multiple versions, using a hierarchical graph that records version sequences and inter-version changes so queries route to the correct revision. Evaluation uses VersionQA, 100 manually curated question-answer pairs over 34 versioned technical documents, scored as accuracy by GPT-4.1 as judge with manual review of all answers. VersionRAG reaches 90% against 58% for naive RAG and 64% for GraphRAG, and 60% on implicit change detection where baselines score 0–10%. The per-category breakdown is the strength: a separate figure for implicit changes exposes a failure mode aggregate accuracy would hide. The omission is that no inter-rater agreement is reported for the judged scoring. I will adapt the category breakdown: rather than one accuracy number, I will report a separate wrong-generation rate, since MuPix10 and MuPix11 share pixel pitch, matrix size and submatrix layout, making cross-generation errors invisible in an aggregate score.
*(145 words)*

---

## 3. NoMIRACL

Thakur, N., Bonifacio, L., Zhang, X., Ogundepo, O., Kamalloo, E., Alfonso-Hermelo, D.,
Li, X., Liu, Q., Chen, B., Rezagholizadeh, M., and Lin, J. (2024). *"Knowing When You
Don't Know": A Multilingual Relevance Assessment Dataset for Robust Retrieval-Augmented
Generation*. arXiv:2312.11361. https://arxiv.org/abs/2312.11361

**Annotation.** NoMIRACL evaluates whether a model given retrieved passages recognises when none are relevant, rather than answering anyway. The dataset splits queries into relevant and non-relevant subsets and scores two quantities: the hallucination rate, how often the model answers from irrelevant passages, and the error rate, how often it declines when the passages were relevant. Separating these is the main strength — a single accuracy number cannot distinguish over-confidence from over-refusal, since a system that always answers and one that always abstains fail differently. The limitation is that relevance is binary, whereas partial relevance is the common case in technical corpora. I will adapt the two-sided scoring: my test set contains one question whose answer is absent from the corpus and several whose answers are present but poorly ranked, so I will score abstention and failure-to-abstain separately instead of folding both into accuracy.
*(142 words)*
