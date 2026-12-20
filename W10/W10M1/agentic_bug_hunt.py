"""Agentic loop from the Week 10 debugging exercise, with all three
planted bugs fixed and structured JSON logging added.

Human-readable progress goes to the terminal; structured JSON goes to
run.jsonl, one object per line.
"""
import json
import logging
import random


class JsonFormatter(logging.Formatter):
    """Render each log record as a single JSON object."""

    def format(self, record):
        entry = {
            "level": record.levelname,
            "event": record.getMessage(),
        }
        entry.update(getattr(record, "fields", {}))
        return json.dumps(entry)


file_handler = logging.FileHandler("run.jsonl")
file_handler.setFormatter(JsonFormatter())

log = logging.getLogger("pipeline")
log.setLevel(logging.INFO)
log.addHandler(file_handler)

SEED = 0
MAX_CONTEXT = 222  # 280-char model limit minus the 58-char prompt wrapper


def tool_search_papers(query):
    # FIX 1: raise explicitly instead of returning [] silently, so a tool
    # failure is distinguishable from a genuine empty result in the trace.
    if "rare" in query:
        raise LookupError(f"query={query}")
    return [f"paper-{i}:{query}" for i in range(3)]


def fake_llm(prompt):
    if len(prompt) > 280:
        raise RuntimeError("token limit exceeded")
    return "summary:" + prompt[-60:]


def run_pipeline(question, iterations=6):
    # FIX 3: seed the RNG so the strategy sequence is reproducible.
    random.seed(SEED)

    history = ""
    decisions = ["broaden", "narrow", "rephrase"]

    log.info("run_start", extra={"fields": {
        "question": question, "iterations": iterations, "seed": SEED}})

    for i in range(iterations):
        step = random.choice(decisions)
        query = f"{question} | strategy={step}"
        if i == 2:
            query = "rare-event " + query

        try:
            papers = tool_search_papers(query)
        except LookupError as e:
            log.info("tool_failure", extra={"fields": {
                "iter": i, "step": step, "query": query, "error": str(e)}})
            print(f"iter={i} TOOL_FAILURE query={query}")
            continue

        joined = "\n".join(papers)

        # FIX 2: bound the context to a stated budget instead of letting it
        # grow without limit until the model rejects the prompt.
        history += f"\n[ITER {i}] query={query}\n{joined}\n"
        history = history[-MAX_CONTEXT:]

        prompt = f"You are a physics assistant. Use context:\n{history}\nAnswer briefly."
        answer = fake_llm(prompt)

        log.info("llm_call", extra={"fields": {
            "iter": i, "step": step, "query": query,
            "prompt_len": len(prompt), "answer": answer}})
        print(f"iter={i} answer={answer[:50]!r}")


if __name__ == "__main__":
    run_pipeline("quantum oscillation constraints")