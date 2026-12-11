"""Command-line interface for Cal Tracker.

  python main.py                      interactive mode (type 'exit' to quit)
  python main.py "vada pav"           one lookup, table output
  python main.py "vada pav" --json    one lookup, JSON output
  python main.py "dalcha" --debug     also show search and error details
"""

import argparse
import logging
import sys

from rich.console import Console
from rich.text import Text

from app.config import get_settings
from app.errors import ConfigError
from app.formatter import render_result, result_to_json
from app.pipeline import PipelineResult, run_pipeline

console = Console()                 # results
err_console = Console(stderr=True)  # errors and debug output

EXIT_OK = 0
EXIT_FAILED = 1   # not a food, or the lookup failed
EXIT_CONFIG = 2   # bad configuration or bad command-line usage
EXIT_WORDS = {"exit", "quit"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="main.py",
        description="Look up calories and macros for a food "
        "(English, Hinglish, or regional names).",
    )
    parser.add_argument(
        "food", nargs="*", help="food name, e.g. 'vada pav' (quotes are optional)"
    )
    parser.add_argument(
        "--json",
        dest="as_json",
        action="store_true",
        help="print JSON instead of a table",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="show search provider activity and full error details",
    )
    return parser


def setup_logging(debug: bool) -> None:
    """Silent by default. With --debug, show our own logs plus third-party warnings."""
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    logging.basicConfig(
        level=logging.WARNING if debug else logging.CRITICAL,
        handlers=[handler],
    )
    if debug:
        logging.getLogger("app").setLevel(logging.DEBUG)


def lookup(food: str, *, as_json: bool, debug: bool) -> PipelineResult:
    """Run one lookup and print the result."""
    if as_json or debug:
        # No spinner: it would write into the JSON stream or mix with debug logs.
        result = run_pipeline(food)
    else:
        with console.status("Looking up nutrition facts..."):
            result = run_pipeline(food)

    if as_json:
        print(result_to_json(result))
    else:
        target = err_console if result.status == "error" else console
        target.print(render_result(result))
        if debug and result.exception is not None:
            exc = result.exception
            err_console.print(
                Text(f"[debug] {type(exc).__name__}: {exc}", style="dim")
            )
    return result

def interactive(*, debug: bool) -> None:
    """Prompt for foods repeatedly until the user exits."""
    console.print("Cal Tracker - type a food name, or 'exit' to quit.")
    while True:
        try:
            raw = console.input("[bold cyan]Food>[/] ").strip()
        except (EOFError, KeyboardInterrupt):  # Ctrl+Z / Ctrl+C at the prompt
            console.print()
            return
        if not raw:
            continue
        if raw.lower() in EXIT_WORDS:
            return
        try:
            lookup(raw, as_json=False, debug=debug)
        except KeyboardInterrupt:  # Ctrl+C during a lookup: cancel, keep going
            console.print("Lookup cancelled.")

def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    food = " ".join(args.food).strip()

    if args.as_json and not food:
        parser.error("--json needs a food name (interactive mode prints tables only)")

    setup_logging(args.debug)
    try:
        get_settings()  # fail fast on a missing key, before any lookup
    except ConfigError as exc:
        err_console.print(Text(f"Configuration error: {exc}", style="red"))
        return EXIT_CONFIG

    if food:
        result = lookup(food, as_json=args.as_json, debug=args.debug)
        return EXIT_OK if result.status == "ok" else EXIT_FAILED

    interactive(debug=args.debug)
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())