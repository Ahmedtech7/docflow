"""Task 4.1: send one prompt to the LLM from the terminal and print the answer.

    uv run python ask_llm.py "Explain what a database index is in one sentence."
    uv run python ask_llm.py "Hello" --system "Answer in Arabic." --temperature 0 --max-tokens 100
    uv run python ask_llm.py "Hello" --fake        # no key and no network
    make ask PROMPT="Hello"

Only printing and exit codes live here; the client logic is in llm.py.
Exit status: 0 = answer printed, 1 = LLM or settings error, 2 = bad command-line arguments.
"""

import argparse
import sys

from pydantic import ValidationError

from config import Settings
from llm import DEFAULT_MAX_TOKENS, DEFAULT_TEMPERATURE, FakeLLMClient, LLMClient, LLMError


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Send one prompt to the DocFlow LLM client.")
    parser.add_argument("prompt", help="the question or instruction to send")
    parser.add_argument("--system", help="optional system prompt (how the model should behave)")
    parser.add_argument("--temperature", type=float, default=DEFAULT_TEMPERATURE)
    parser.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)
    parser.add_argument("--fake", action="store_true", help="use FakeLLMClient (no key needed)")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    try:
        client = FakeLLMClient() if args.fake else LLMClient.from_settings(Settings())
    except ValidationError as error:
        # Print only the invalid field names, never the values.
        fields = ", ".join(str(e["loc"][0]).upper() for e in error.errors())
        print(f"Error: invalid settings: {fields}", file=sys.stderr)
        return 1
    try:
        result = client.generate(
            args.prompt,
            system_prompt=args.system,
            temperature=args.temperature,
            max_tokens=args.max_tokens,
        )
    except LLMError as error:
        # Errors go to stderr with a non-zero exit status.
        print(f"Error: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    finally:
        client.close()

    print(result.text)
    print()
    print(f"model: {result.model}")
    print(f"latency: {result.latency_seconds}s")
    if result.total_tokens is not None:
        print(
            f"tokens: {result.prompt_tokens} prompt + {result.completion_tokens} completion"
            f" = {result.total_tokens}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
