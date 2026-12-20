# Week 2 Mtg 1 — crib sheet

Try the notebook first. This is for checking, and for the debrief.

---

## Cell (b) — `count_tokens`

```python
def count_tokens(prompt: str, model: str) -> int:
    """Return the number of tokens `prompt` becomes under `model`'s encoding."""
    try:
        enc = tiktoken.encoding_for_model(model)
    except KeyError:
        # tiktoken only knows OpenAI's hosted model names. Anything else
        # (open-weights models, other providers) falls back to the current
        # default encoding rather than crashing.
        enc = tiktoken.get_encoding('o200k_base')
    return len(enc.encode(prompt))
```

**Empty string → 0.** `enc.encode('')` returns `[]`, so `len` is 0 and no special case is
needed. The instructor's question is checking whether you *verified* that rather than
assumed it — plenty of plausible implementations would return 1 or raise.

**Why the `try/except` matters.** `encoding_for_model('openai/gpt-oss-120b')` raises
`KeyError`. tiktoken maintains a hardcoded map of OpenAI model names to encodings; your
Groq model isn't in it. Without the fallback, your function crashes on the very model
you're actually calling.

**The honest caveat worth mentioning in class:** this counts tokens in the *raw string*.
The API reports more, because the chat format wraps each message in role markers and
delimiters. Our test call showed 78 prompt tokens for a 9-word question. So
`count_tokens` gives you a lower bound on what you'll be billed, not the exact figure.

---

## Cell (c) — the two bugs

### Bug 1: misspelled model name

- **Planted as:** `groq/openai/gpt-oss-102b` (digits transposed — should be `120b`)
- **Raises:** `litellm.NotFoundError`, HTTP **404**, `code: model_not_found`
- **In the instructor's OpenAI version:** `gtp-4o-mini` → `openai.NotFoundError`, also 404

Fails immediately and names the offending string in the error message. Diagnosis is
near-instant once you read past the traceback to the final line.

### Bug 2: `temperature=2.0`

- **Raises:** *nothing.* OpenAI's valid range is `[0, 2]` inclusive, so 2.0 is legal.
- **Symptom:** accepted request, degraded output — rambling, occasionally incoherent.
- **Hard edge:** `temperature=2.5` or `3.0` → HTTP **400**, `BadRequestError`.

Note the instructor's own wording hedges: "will *either* raise a validation error *or*
produce incoherent output." On OpenAI at exactly 2.0, it's the second. This is the
better bug of the two, pedagogically — it fails silently.

**Provider ceilings differ:**

| Provider | temperature range |
|---|---|
| OpenAI | `[0, 2]` |
| Anthropic | `[0, 1]` |

The same call that passes on OpenAI is rejected by Anthropic. Worth knowing before
Assignment 2, which touches both APIs.

---

## Debrief answers

**"Which bug took longer to find and why?"**

The temperature one, by a wide margin. The model name threw a 404 with the bad string
quoted in the error. The temperature was accepted silently — nothing signals a problem
except output quality, and you only notice that if you're reading critically. Loud
failures are cheap; silent ones cost you.

**"Was the binding energy answer numerically correct?"**

Fill in from your run. Two things to check, not one:

| nuclide | BE/A (MeV) |
|---|---|
| Ni-62 | **8.7945** ← actual peak |
| Fe-58 | 8.792 |
| Fe-56 | 8.790 |

The instructor's key of 8.79 MeV is right for Fe-56. But the prompt asserts Fe-56 *is*
the peak, and it isn't — Ni-62 is. Fe-56 dominates in stellar cores because it has the
lowest mass per nucleon and photodisintegration equilibrium favours it, not because it
tops the binding-energy curve.

So: did the model get the number right, *and* did it swallow the false premise? Most
models will confidently explain why Fe-56 is the peak. That's a more interesting failure
than a wrong digit, and it's a good thing to raise when he opens the floor.

**"Does a wrong number in a fluent sentence look different from a right number?"**

No. Fluency comes from the same next-token machinery whether or not the content is true;
there's no internal marker separating them. That's the entire argument for external
verification, and it's what Meeting 2's responsible-use discussion builds on.

---

## Things specific to your setup

- You're on **`openai/gpt-oss-120b` via Groq**, not `gpt-4o-mini` via OpenAI. Different
  weights, different answers. Say so in the debrief.
- It's a **reasoning model** — it returns a separate `reasoning` field alongside
  `content`, and burns tokens thinking before it answers. If a cell prints nothing,
  check `resp.choices[0].message.reasoning` and raise `max_tokens` before concluding the
  call failed.
- Groq has **retired the Llama chat models**. If a model name 404s, list what's actually
  available:

  ```bash
  curl -s https://api.groq.com/openai/v1/models \
    -H "Authorization: Bearer $GROQ_API_KEY" | python -m json.tool | grep '"id"'
  ```

---

## Still needed from the instructor

1. **Course repo URL** — the real notebook is at
   `exercises/week02/meeting1_token_explorer.ipynb`.
2. **litellm fallback URL** from the course README — his documented path for students
   without OpenAI keys, which is the situation you're in.
