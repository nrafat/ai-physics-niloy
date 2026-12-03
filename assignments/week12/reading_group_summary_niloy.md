# Reading Group Summary — Week 12 Combined Seminar

**N. R. Niloy — PHYS 7440**

## Dai, Ischebeck, Sapinski & Grycner, *Application of Large Language Models for the Extraction of Information from Particle Accelerator Technical Documentation* (arXiv:2509.02227)

**Main claim.** A locally hosted retrieval-augmented chatbot over 58 legacy PSI beam-instrumentation documents can make retiring physicists' knowledge searchable well enough to be useful operationally.

**Strongest aspect of the evaluation.** The benchmark is 100 question–answer pairs written by two domain experts, each tied to a gold reference file, and retrieval and generation are scored separately — recall@k and MRR@k for retrieval, answer accuracy for generation. That separation means a failure can be attributed to the right stage, which is exactly the diagnostic my own project needed.

**Weakest aspect.** There is no non-LLM baseline at all: no keyword search, no BM25. Without one, the reported accuracy cannot be read as evidence that the language model is doing the work rather than the retriever. Scoring compounds this, since a Gemma model judges answers produced by a Gemma model, with no reported human check.

**Question for the authors.** How much of your reported answer accuracy would survive a plain keyword-search baseline on the same 100 questions?

## Sasaoka, Takahashi, Hou & Somiya, *Localization of Gravitational Waves Using Machine Learning* (arXiv:2202.12784)

**Main claim.** A temporal convolutional network combined with a prior ANN classifies gravitational-wave sources into sky sectors faster than matched filtering, and adding KAGRA to the detector network improves localization.

**Strongest aspect.** The ablation is thorough: three architectures across sector counts from 18 to 200, broken out by SNR and declination, with wall-clock timings reported.

**Weakest aspect.** Training and test data come from the same simulator with Gaussian noise, so nothing shows how the method handles real detector glitches. The speed claim is also inherited from cited work rather than measured against matched filtering directly.

**Question for the authors.** How far does sector accuracy degrade on real O3 strain containing glitches?
