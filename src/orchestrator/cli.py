from __future__ import annotations

import argparse
import json

from dotenv import load_dotenv

from orchestrator.graph import TEAM
from orchestrator.state import blank_state


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Multi-agent orchestrator")
    parser.add_argument("task", nargs="+", help="What the team should produce")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    task = " ".join(args.task)

    print(f"\nOrchestrating: {task}\n")
    final = TEAM.invoke(blank_state(task))

    if args.json:
        print(json.dumps(final, indent=2, default=str))
        return

    print("Dispatch log:")
    for line in final.get("log") or []:
        print(f"  - {line}")
    print("\nDeliverable:\n")
    print(final.get("final") or final.get("draft") or "(empty)")
    if final.get("code"):
        print("\n--- code ---\n")
        print(final["code"])
    if final.get("review"):
        print("\n--- review ---\n")
        print(final["review"])


if __name__ == "__main__":
    main()
