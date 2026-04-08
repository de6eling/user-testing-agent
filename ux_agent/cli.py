"""CLI entry point for ux-agent."""

import argparse
import sys

from .config import list_personas, list_tasks


def main():
    parser = argparse.ArgumentParser(
        prog="ux-test",
        description="AI-powered usability testing with vision-based browser automation",
    )
    subparsers = parser.add_subparsers(dest="command")

    # run command
    run_parser = subparsers.add_parser("run", help="Run a usability test")
    run_parser.add_argument("--persona", required=True, help="Persona name (without .yaml)")
    run_parser.add_argument("--task", required=True, help="Task name (without .yaml)")
    run_parser.add_argument("--url", help="Start URL (overrides task file)")
    run_parser.add_argument("--base-url", help="Base URL for relative start URLs")
    run_parser.add_argument("--llm", help="LLM override: provider/model (e.g. openai/gpt-4.1)")
    run_parser.add_argument("--cdp-url", help="Chrome DevTools Protocol URL (e.g. http://localhost:9222)")

    # list command
    list_parser = subparsers.add_parser("list", help="List available personas or tasks")
    list_parser.add_argument("what", choices=["personas", "tasks"])

    args = parser.parse_args()

    if args.command == "list":
        items = list_personas() if args.what == "personas" else list_tasks()
        label = "personas" if args.what == "personas" else "tasks"
        print(f"Available {label}:")
        for item in items:
            print(f"  {item}")

    elif args.command == "run":
        from .orchestrator import run_test_sync
        try:
            run_test_sync(
                persona_name=args.persona,
                task_name=args.task,
                url=args.url,
                base_url=args.base_url,
                llm_override=args.llm,
                cdp_url=args.cdp_url,
            )
        except FileNotFoundError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)
        except KeyboardInterrupt:
            print("\nAborted.", file=sys.stderr)
            sys.exit(130)

    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
