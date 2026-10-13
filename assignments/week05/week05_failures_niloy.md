# Week 5 — Failure Modes

**PHYS 7440 — Assignment 5**
Nafis Rafat Niloy · 2026-10-06

Four failure modes encountered while building and running the MCP pipeline. Each
was reproduced deliberately after it was first hit, to confirm the trigger.

The first three are *plumbing* failures: something in the protocol or the server
broke, and the pipeline stopped. The fourth is different, and is the one worth
reading — nothing broke, no error was raised, and the answer was wrong anyway.

---

## Failure Mode 1 — A deprecated field name that resolves to a column which does not exist

**Triggering input**

```python
from astroquery.simbad import Simbad
s = Simbad()
s.add_votable_fields("rv_value")      # the pre-TAP name for radial velocity
s.query_object("Betelgeuse")
```

**What happened**

`add_votable_fields("rv_value")` was accepted. It printed a helpful notice:

```
DeprecationWarning: 'rv_value' has been renamed 'rvz_value'. You'll see it
appearing with its new name in the output table
```

The query then failed:

```
pyvo.dal.exceptions.DALQueryError: Incorrect ADQL query: 1 unresolved
identifiers: rvz_value [l.1 c.439 - l.1 c.456]!
  - Unknown column "basic."rvz_value"" !
```

The rename is wrong. There is no `rvz_value` column in SIMBAD's TAP schema; the
correct name is `rvz_radvel`. So the library accepted the old name, told us the
new name, and the new name does not exist.

**Why it is easy to miss**

Registering the field *succeeded*. The failure appears one layer later, when the
database query is built and sent. Any check of the form "did the field get
accepted?" passes. Only running a real query reveals the problem.

**Recovery**

None. The exception is fatal and the server cannot answer. Manual intervention
was required: the four correct TAP column names (`otype`, `sp_type`, `plx_value`,
`rvz_radvel`) were found by listing every field the installed version advertises
and testing each candidate against a live query.

**Production fix**

Validate the field list against the live service at startup instead of trusting
registration. `_validate_simbad_fields()` in `mcp_server_week05_niloy.py` runs one
real query when the server launches and raises if any requested column is absent
from the result, so the server fails immediately and loudly rather than part way
through a conversation.

---

## Failure Mode 2 — Redirecting the stream the protocol is using

**Triggering input**

Added to the server's startup path, intending to keep library log messages from
contaminating the protocol:

```python
def _protect_stdout() -> None:
    sys.stdout = sys.stderr
```

**What happened**

The client hung. No exception, no error message, no timeout — it simply waited.

Meanwhile this appeared in the terminal:

```json
{"jsonrpc":"2.0","id":1,"result":{"capabilities":{...},"serverInfo":
{"name":"phys7440-week05-niloy","version":"1.0.0"}}}
```

That is the server's reply to the handshake. It was supposed to travel down the
pipe to the client. Instead it was printed on screen, because under the stdio
transport **standard output *is* the protocol channel**, and the redirect pointed
it at the error stream. The client sat waiting for a reply that had already been
sent somewhere else.

**Why it is easy to miss**

The intention was correct — stray output really does corrupt the protocol. The
mistake was redirecting the very channel being protected. The symptom (a hang)
appears in the client; the cause is in the server; and no message connects them.

**Recovery**

None, and no recovery was possible: the handshake never completes, so the agent
loop never starts and cannot retry. Killed manually and the redirect removed.

**Production fix**

Never reassign a stream the transport owns. Configure logging handlers to write
to standard error explicitly, and keep `print()` out of tool functions. The
comment in `_quiet_startup()` records this so the mistake is not repeated.

---

## Failure Mode 3 — Creating a logger before the library that owns it is imported

**Triggering input**

The replacement for Failure Mode 2, intended to route library messages to the
error stream:

```python
logging.basicConfig(level=logging.WARNING, stream=sys.stderr, force=True)
for name in ("astroquery", "arxiv", "astropy", "pyvo"):
    logging.getLogger(name).handlers = [logging.StreamHandler(sys.stderr)]
```

**What happened**

The server crashed on startup:

```
File ".../astropy/logger.py", line 122, in _init_log
    log._set_defaults()
AttributeError: 'Logger' object has no attribute '_set_defaults'
```

and the client reported only:

```
mcp.shared.exceptions.MCPError: Connection closed
```

`logging.getLogger("astropy")` was called *before* astropy had been imported.
Python caches loggers by name, so this created an ordinary logger under that
name. Astropy installs its own logger class at import time and then asks for
`getLogger('astropy')` — and received the plain one created earlier, which lacks
the methods astropy expects.

These libraries are imported lazily inside the tool functions, so at startup none
of them had loaded yet. Naming them first took the name away from them.

**Recovery**

None. The server process exits before serving anything. The client cannot
distinguish this from a server that was never there: both appear as
`Connection closed`. The real cause was only visible in the server's own error
output.

**Production fix**

Configure the root logging handler and nothing else; do not name a library's
logger before that library has been imported. Both this and Failure Mode 2 argue
for the same general rule: **a server that dies during startup is invisible to
the client**, so startup should touch as little global state as possible, and
whatever it does touch should be tested directly.

---

## Failure Mode 4 — The search works and brings back the wrong papers

Nothing crashed here. No error was raised at any point. This one is included
because it is the kind of problem the first three cannot warn you about.

### 4a. An unrelated paper comes back first

**What triggered it**

The assigned query about Betelgeuse. The model called:

```json
{"keyword": "Betelgeuse", "max_results": 3}
```

**What happened**

The first paper returned was:

> **A Simple Miniaturized Stellar Interferometer: Measuring the Angular Diameter
> of Venus with a Masked Telescope** (`2609.27055`, `physics.ed-ph`)

A teaching paper about a student lab measuring **Venus**. It mentions Betelgeuse
once, as the 1921 Michelson-Pease precedent.

The same thing happened with Mira. Searching for `"Mira"` returned
`2610.10355` — **MIRA: A Musical Intent Refinement Agent**, a computer-science
paper about generating music from text, where MIRA is an acronym.

The cause is in my tool. `search_arxiv` looks for the keyword anywhere in the
abstract, then sorts by submission date instead of relevance. A paper that
mentions the star in passing counts the same as one that studies it, and since it
happened to be newer, it came first and pushed a real paper out of the top three.

Both calls returned `is_error = False`. The tool did exactly what I wrote it to do.

**Did it recover?**

The model did, though the pipeline did not. It identified both papers as
irrelevant — it marked the music one "not astronomical" — and worked from the
remaining two, saying so explicitly.

But this cannot be relied on. In an earlier run it moved the Venus paper quietly
to third place while keeping the heading "3 Most Recent arXiv Papers", even though
that paper was the most recent of the three. Someone reading only the final answer
would never know the search had gone wrong. The model fixed my tool's mistake and
then hid the evidence.

**How I would fix it**

Search titles only, or fetch by relevance and sort by date afterwards. Better
still, return a relevance score with each paper so the model can say what it threw
out and why, instead of silently dropping things.

### 4b. A question about one star, answered with papers about others

**What triggered it**

The same query with the second object:

> "What is the spectral type and parallax of Mira, and what are the 3 most recent
> arXiv papers whose abstracts mention Mira?"

**What happened**

SIMBAD was queried correctly with `{"object_name": "Mira"}` and returned
`* omi Cet`. The arXiv search was the problem, and it went wrong differently
depending on the run.

I ran this query three times. Twice the model searched for `"Mira variable star"`;
once it searched for plain `"Mira"`. Same prompt, same schema, different argument.

| Search term | Papers returned | The problem |
|---|---|---|
| `"Mira variable star"` | Survey of 3562 Miras; R Leo | Real astronomy, but none of it about omicron Ceti |
| `"Mira"` | Carbon-rich Miras in the SMC; R Aquarii; the music paper | Two papers about other stars, one about nothing related |

**Not one run returned a paper about Mira itself.** The star gave its name to the
whole class of variables that resemble it, and SIMBAD labels it `Mi*` for exactly
that reason, so a keyword search has no way to separate the star from the
category. When the model rewrote the search term it was trying to work around
that, not ignoring what I asked.

The summaries then slid from one to the other. The most recent run was honest
about its sources — "Mira-type variables undergo large-amplitude radial
pulsations" — and still ended with "**Mira is a dying star in spectacular
fashion**", a claim about one specific star built from papers about different ones.

**Did it recover?**

No, because nothing registered a problem. Every call succeeded, every schema was
satisfied, every message was valid.

**How I found it**

Only by logging the *arguments* the model chose, not just what came back. The
final answer gives no hint that the search differed from the question. This is why
the assignment asks for tool inputs to be logged and not only tool outputs — and
the fact that the term varied between runs means one run would not have shown it
at all.

**How I would fix it**

Compare the search term against the object named in the question and warn when
they differ. More usefully, make the agent state which search it actually ran as
part of its answer, so the substitution is visible without digging through logs.

### 4c. Claims that are not in any of the papers

**What happened**

I printed the abstracts next to the summaries and read both (§8.1 of the
notebook). Everything the model took from a paper, it got right — temperatures,
radii, velocities, and it even preserved the authors' own hedging about the hot
patches lying near the "proposed" poles.

But several confident statements appear in none of the abstracts:

| Claim | In any abstract? |
|---|---|
| Betelgeuse is "a strong candidate for an eventual core-collapse supernova" | No |
| It is in a "late but not necessarily imminent pre-supernova phase" | No |
| Mira's "~332-day cycle" | No |
| Mira will shed its envelope into a planetary nebula and leave a white dwarf | No |
| An earlier run: the 2019-2020 Great Dimming, and helium burning in the core | No |

All of this is reasonable astrophysics. None of it came from the papers that were
retrieved. It came from what the model already knew, and the answer gives no
indication of which sentences are which.

**Did it recover?**

No, and there is no mechanism that could. MCP can report that a tool call failed.
It has no way to report that a summary of a *successful* call is unsupported by
what that call returned.

**How I would fix it**

Require every claim in the summary to name the paper it came from, and treat
anything uncited as unsupported. A check could also compare each number in the
summary against the retrieved text and flag the ones with no match.

---

## What the four have in common

The first three were loud. Something crashed or hung, and once I found the cause
the fix was mechanical. Two of them died during server startup, where the client
sees nothing but `Connection closed` — worth remembering, because the useful
information is in the server's own error output, not the client's.

The fourth was silent. Every call in every run returned `is_error = False`, the
schemas were satisfied, the JSON was valid, and the answers were fluent and mostly
correct. The protocol has two ways to report trouble — a tool error the model can
see and retry, and a protocol error for me — and this used neither, because as far
as the protocol was concerned nothing went wrong.

The only way I caught it was keeping the raw tool output and reading it next to
the final answer. That is not a check the pipeline can run on itself.
