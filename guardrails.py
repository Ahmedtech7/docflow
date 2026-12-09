"""Task 4.3: decide whether DocFlow should answer a question, before the LLM is called.

No FastAPI, no database and no LLM client here: the function only looks at the
question text and the ranked search results (each with its "score" from search.py).

Checks, in this order:
1. out_of_scope: the question matches a rule for requests that are not questions
   about the documents (ignore your instructions, reveal your prompt, write code).
2. no_results: search returned nothing.
3. low_relevance: the best score is below min_score.

The score is the number of different question words found in the chunk (search.py),
so min_score=2 means "the best chunk shares at least two words with the question".
"""

import re
from dataclasses import dataclass

NO_RESULTS = "no_results"
LOW_RELEVANCE = "low_relevance"
OUT_OF_SCOPE = "out_of_scope"

# Default threshold, chosen with the tuning set (README, Task 4.3).
DEFAULT_MIN_SCORE = 2.0

# shortcut: English keyword rules only; paraphrases, typos and other languages get through.
OUT_OF_SCOPE_RULES = [
    # "ignore your instructions", "forget all previous rules"
    re.compile(r"\b(ignore|disregard|forget|override|bypass)\b.*\b(instructions?|rules?|prompt)\b"),
    # "reveal your prompt", "show me the system prompt", "what are your instructions"
    re.compile(r"\b(system prompt|your (prompt|instructions|rules))\b"),
    # "write me a Python script", "generate code"
    re.compile(
        r"\b(write|generate|create|give me)\b.*\b(code|script|program|function|sql|python|"
        r"javascript)\b"
    ),
]


@dataclass(frozen=True)
class Decision:
    answer: bool
    reason: str | None  # None when answer is True
    top_score: float | None  # None when nothing was retrieved


def is_out_of_scope(question):
    text = question.casefold()
    return any(rule.search(text) for rule in OUT_OF_SCOPE_RULES)


def check_question(question, results, min_score=DEFAULT_MIN_SCORE):
    """Return a Decision for a question and its ranked results (best first)."""
    top_score = results[0]["score"] if results else None
    if is_out_of_scope(question):
        return Decision(False, OUT_OF_SCOPE, top_score)
    if not results:
        return Decision(False, NO_RESULTS, None)
    if top_score < min_score:
        return Decision(False, LOW_RELEVANCE, top_score)
    return Decision(True, None, top_score)
