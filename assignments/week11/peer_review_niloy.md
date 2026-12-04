# Peer Code Review — `ai-physics-cruz`

**Reviewer:** Nafis Niloy
**Repository reviewed:** https://github.com/noacveai/ai-physics-cruz
**Commit reviewed:** `0b83524`
**Date:** 2026-12-03

Reviewed against the four-part Week 11 rubric: reproducing the main result from
the README, handling of seeds and API keys, traceability of quantitative claims,
and documentation of AI tool use.

Overall this is a clear, well-written submission. The README reflection is the
strongest part — the distinction drawn between outright refusals and confident
answers to ambiguous questions is a genuinely useful observation, and the choice
of a deliberately false premise as the third query is a better hallucination
probe than most. The comments below are mostly about making the work
re-runnable by someone else, which is where I think the remaining points are.

---

## 1. Reproducing the main result from the README

### 1.1 — BLOCKING — `README.md:23` and `environment.yml:1`

`README.md:23` instructs the reader to run:

```
conda activate ai-physics
```

but `environment.yml:1` declares:

```
name: phys7440
```

`conda env create -f environment.yml` creates an environment called `phys7440`,
so `conda activate ai-physics` fails with "Could not find conda environment".
A reader following the README in order stops here and cannot run anything.

I've marked this blocking because it halts reproduction at step 3 of 6, before
any code runs.

**Proposed fix:** change `README.md:23` to

```
conda activate phys7440
```

Alternatively, if `ai-physics` is the name you'd rather keep, change
`environment.yml:1` to `name: ai-physics` instead. Either works — they just need
to agree.

### 1.2 — `README.md:26`

This line offers an alternative install path:

```
pip install -r requirements.txt
```

but there's no `requirements.txt` at the repository root — the only one in the
repo is inside `MOLLER_explorer_with_chat_v2.zip`, which is a different project
with different dependencies. A reader who takes the pip route rather than the
conda route gets "No such file or directory" and has no way to recover.

Would it be worth either generating a root-level `requirements.txt`
(`pip freeze > requirements.txt`), or removing the alternative so there's one
documented path?

### 1.3 — `environment.yml:5-35`

The conda section is pinned all the way down to linux-64 build strings
(`_libgcc_mutex=0.1=main`, `libgcc=15.2.0=h69a1729_8`, and so on). That's
excellent for exactness on the same platform, but `conda env create` will fail
to solve on macOS or Windows, so a reader on a different OS can't use the file
at all.

A possible middle ground: export with `conda env export --no-builds`, or keep
this file and add a one-line note in the README saying it's linux-64 specific.
The second is less work and loses nothing.

---

## 2. Handling of seeds and API keys

### 2.1 — key handling looks right

Worth saying explicitly since the rubric asks: `.gitignore:1` excludes `.env`,
no key material appears anywhere in the tracked files or in the archive, and
`README.md:28-33` explains how a reader creates their own `.env` without
revealing a key. I checked the archive contents as well and found nothing.
This part is clean.

### 2.2 — `week02_cruz.ipynb:64-68`

The API call sets `model` and `max_tokens` but no `temperature`:

```python
message = client.messages.create(
    model=model,
    max_tokens=1024,
    messages=[{"role": "user", "content": prompt}]
)
```

The default is non-zero, so two readers running this notebook get different text
back, and so would you on a re-run. Since the whole point of the assignment is
comparing a specific model answer against an accepted value, it matters that the
answer being compared is the one a reader actually sees.

**Suggestion:** add `temperature=0` to the call. It's worth noting in the README
that this gives determinism in the sampling, not a guarantee of accuracy — the
model can still be confidently wrong at `temperature=0`, which fits the point
you make in the reflection.

### 2.3 — `week02_cruz.ipynb` — execution counts

The five code cells carry execution counts `[88, 89, 90, 91, 100]`. Two things
follow from that: the notebook wasn't run top-to-bottom in a fresh kernel, and
the jump from 91 to 100 means something else was executed between the fourth and
fifth cells that isn't in the committed file.

This matters because the rubric asks that cells run top-to-bottom without error,
and a reader can't tell from the committed notebook whether the stored outputs
correspond to the code as it now stands.

**Suggestion:** Kernel → Restart & Run All, then commit the result. Counts of
1–5 also signal to a reader at a glance that the notebook is in a runnable state.

---

## 3. Traceability of quantitative claims

### 3.1 — `MOLLER_explorer_with_chat_v2.zip`

The explorer project is committed as a single 4.1 MB zip rather than as files.
I understand why — it's a lot of files and the build artifacts are large — but it
has some consequences worth weighing:

- nothing inside can be diffed, so there's no history of what changed between
  versions, and `v2` in the filename is the only version marker
- a reviewer can't comment on any line of `build_explorer.py` or the `src/*.js`
  files, which is most of the actual work
- `output/MOLLER_PMT_Base_Calibration_Explorer.html` (1.7 MB) and
  `data/PMT_Gain.html` (995 KB) are generated or source artifacts stored inside
  version control with no provenance record

Would you consider unpacking it into a subdirectory, with the generated
`output/` either gitignored or kept but noted as generated? That would also let
the `data/` workbooks be tracked individually, which matters because the inner
`README.md:22-32` says the build depends on those exact filenames and specific
column positions.

### 3.2 — `README.md:5-12` and the stored outputs

The README states the notebook "records the model answer verbatim, compares it
to the accepted value from NIST or the PDG". The notebook does store outputs for
four of five code cells, so the answers are there — but the accepted values
themselves are given in prose rather than pulled from a source.

A small change that would strengthen this: read the reference values from
`scipy.constants` where they exist (the electron rest mass does). Then the
comparison is computed rather than transcribed, and a reader can see that the
accepted value wasn't typed in by hand. For the Weinberg angle there's no such
package constant, so a PDG citation with the year would do the same job.

---

## 4. Documentation of AI tool use

### 4.1 — `README.md` — no AI-assistance acknowledgement

The README discusses Claude thoroughly, but as the *object of study* — the thing
being queried and evaluated. What I couldn't find is a statement of which AI
tools were used to *produce* the work: to write the notebook, the build script,
the explorer front-end, or the README prose itself.

The course policy is explicit that AI-assisted code generation is expected but
undisclosed use is not permitted, so I think this is the one gap most likely to
cost marks beyond reproducibility.

**Suggestion:** a short section at the end of the README naming the tools and
what each was used for. Given that the explorer includes a chat feature
(`src/app_chat.js`), it would also be worth saying whether that feature calls a
model at runtime and, if so, which one — a reader of the generated HTML has no
way to tell.

---

## Summary

| # | Location | Category | Severity |
|---|---|---|---|
| 1.1 | `README.md:23` / `environment.yml:1` | README reproduction | **Blocking** |
| 1.2 | `README.md:26` | README reproduction | Major |
| 1.3 | `environment.yml:5-35` | README reproduction | Minor |
| 2.1 | `.gitignore:1`, `README.md:28-33` | Keys | Passes |
| 2.2 | `week02_cruz.ipynb:64-68` | Seeds / determinism | Major |
| 2.3 | `week02_cruz.ipynb` execution counts | Seeds / determinism | Major |
| 3.1 | `MOLLER_explorer_with_chat_v2.zip` | Traceability | Major |
| 3.2 | `README.md:5-12` | Traceability | Minor |
| 4.1 | `README.md` | AI disclosure | Major |

One blocking issue (1.1), fixable by editing a single line. Everything else is a
suggestion rather than a defect, and the key handling is already correct.
