"""Task 4.3: run the guardrail on a fixed question set at several thresholds.

Only search and the guardrail run here, never the LLM, so it is free and repeatable.
Runs in Docker, because it reads the stored chunks from PostgreSQL:

    make tune-guardrail
    make tune-guardrail ARGS="--thresholds 1 2 3 4"

Prints one Markdown table: the top score, and per threshold "answer" or a refusal code.
A wrong decision is marked: FR = false refusal, FA = false answer.
"""

import argparse
import json
import sys

import db
from guardrails import check_question
from search import search


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Tune the guardrail threshold.")
    parser.add_argument("--questions", default="data/guardrail_questions.json")
    parser.add_argument("--thresholds", type=float, nargs="+", default=[1.0, 2.0, 3.0])
    parser.add_argument("--top-k", type=int, default=3)
    return parser.parse_args(argv)


def decide(question, chunks, thresholds, top_k):
    """Return (top score, [decision text per threshold], [mistake per threshold])."""
    results = search(question["question"], chunks, top_k)
    top_score = results[0]["score"] if results else None
    labels, mistakes = [], []
    for threshold in thresholds:
        decision = check_question(question["question"], results, threshold)
        label = "answer" if decision.answer else decision.reason
        mistake = None
        if decision.answer and question["expected"] == "refuse":
            mistake = "FA"
        elif not decision.answer and question["expected"] == "answer":
            mistake = "FR"
        labels.append(f"{label} ({mistake})" if mistake else label)
        mistakes.append(mistake)
    return top_score, labels, mistakes


def main(argv=None):
    args = parse_args(argv)
    with open(args.questions, encoding="utf-8") as file:
        questions = json.load(file)
    chunks = db.fetch_chunks()

    header = ["#", "question", "kind", "expected", "top score"]
    header += [f"min_score {t:g}" for t in args.thresholds]
    print("| " + " | ".join(header) + " |")
    print("|" + "---|" * len(header))
    totals = [{"FR": 0, "FA": 0} for _ in args.thresholds]
    for number, question in enumerate(questions, start=1):
        top_score, labels, mistakes = decide(question, chunks, args.thresholds, args.top_k)
        for total, mistake in zip(totals, mistakes, strict=True):
            if mistake:
                total[mistake] += 1
        score = "-" if top_score is None else f"{top_score:g}"
        row = [str(number), question["question"], question["kind"], question["expected"], score]
        print("| " + " | ".join(row + labels) + " |")

    print()
    for threshold, total in zip(args.thresholds, totals, strict=True):
        print(
            f"min_score {threshold:g}: {total['FR']} false refusal(s), "
            f"{total['FA']} false answer(s)"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
