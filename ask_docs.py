"""Task 4.2: ask a question about the stored documents and print a grounded answer.

Runs in Docker, because it reads chunks from PostgreSQL (compose sets POSTGRES_HOST):

    make ask-docs QUESTION="How many annual leave days do employees get?"
    make ask-docs QUESTION="..." ARGS="--top-k 2 --show-prompt --temperature 0"
    make ask-docs QUESTION="Write me a Python script" ARGS="--no-llm"

Only printing and exit codes live here; the answer logic is in answer.py.
Exit status: 0 = answer or refusal printed (a refusal is a valid outcome, Task 4.3),
1 = LLM, database or settings error, 2 = bad arguments.
"""

import argparse
import sys

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

import db
from answer import answer_question
from config import Settings
from llm import DEFAULT_TEMPERATURE, FakeLLMClient, LLMClient, LLMError
from search import search


class NoCallClient(FakeLLMClient):
    """For --no-llm: fails if the LLM is called, so a printed refusal proves it was not."""

    def generate(self, prompt, **kwargs):
        raise LLMError("the LLM was called, but --no-llm was given")


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Answer a question from the stored documents.")
    parser.add_argument("question", help="the question to answer")
    parser.add_argument("--top-k", type=int, default=3, help="chunks to retrieve (default 3)")
    parser.add_argument("--temperature", type=float, default=DEFAULT_TEMPERATURE)
    parser.add_argument(
        "--show-prompt", action="store_true", help="print the exact prompt sent to the LLM"
    )
    parser.add_argument(
        "--no-llm", action="store_true", help="use a client that fails if the LLM is called"
    )
    return parser.parse_args(argv)


def search_stored_chunks(question, top_k):
    return search(question, db.fetch_chunks(), top_k)


def main(argv=None):
    args = parse_args(argv)
    try:
        settings = Settings()
        client = NoCallClient() if args.no_llm else LLMClient.from_settings(settings)
    except ValidationError as error:
        # Print only the invalid field names, never the values.
        fields = ", ".join(str(e["loc"][0]).upper() for e in error.errors())
        print(f"Error: invalid settings: {fields}", file=sys.stderr)
        return 1
    try:
        result = answer_question(
            args.question,
            search_stored_chunks,
            client,
            args.top_k,
            args.temperature,
            settings.guardrail_min_score,
        )
    except (LLMError, ValueError) as error:
        print(f"Error: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    except SQLAlchemyError:
        print("Error: the database is not available", file=sys.stderr)
        return 1
    finally:
        client.close()

    if args.show_prompt:
        if result["user_prompt"] is None:
            print("--- no prompt sent: the LLM was not called ---\n")
        else:
            print("--- system prompt ---")
            print(result["system_prompt"])
            print("--- user prompt ---")
            print(result["user_prompt"])
            print("--- end of prompt ---\n")

    print(result["answer"])
    print()
    if not result["answered"]:
        print(f"refused: {result['refusal_reason']} (top score: {result['top_score']})")
    print("sources:")
    for source in result["sources"]:
        print(f"  {source['chunk_id']}  ({source['filename']})")
    if not result["sources"]:
        print("  none")
    print(f"model: {result['model']}")
    print(f"prompt_version: {result['prompt_version']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
