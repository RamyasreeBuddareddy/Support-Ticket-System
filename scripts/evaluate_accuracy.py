"""Measure category accuracy on a user-labelled CSV file.

Reports AI (Groq) accuracy and rule-based fallback accuracy SEPARATELY.
Does not invent or fabricate any sample data or results.

Usage:
    python scripts/evaluate_accuracy.py
    python scripts/evaluate_accuracy.py --csv scripts/labelled_tickets.csv
    python scripts/evaluate_accuracy.py --rules-only
"""

import argparse
import csv
import sys
from pathlib import Path

# Allow importing `app` when running this script directly from the project root.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app import config  # noqa: E402
from app.schemas.ticket import TicketCategory  # noqa: E402
from app.services.ai_triage import triage_with_groq  # noqa: E402
from app.services.fallback_triage import triage_with_rules  # noqa: E402

REQUIRED_COLUMNS = {"title", "description", "expected_category"}
VALID_CATEGORIES = {c.value for c in TicketCategory}


def load_labelled_rows(csv_path: Path) -> list[dict[str, str]]:
    """Read and validate rows from the labelled CSV file."""
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or not REQUIRED_COLUMNS.issubset(set(reader.fieldnames)):
            raise ValueError(
                f"CSV must contain header columns: {', '.join(sorted(REQUIRED_COLUMNS))}"
            )

        rows: list[dict[str, str]] = []
        for idx, row in enumerate(reader, start=2):
            title = (row.get("title") or "").strip()
            description = (row.get("description") or "").strip()
            expected = (row.get("expected_category") or "").strip()

            if not title or not description or not expected:
                raise ValueError(f"Row {idx} has an empty title, description, or expected_category.")
            if expected not in VALID_CATEGORIES:
                raise ValueError(
                    f"Row {idx} has invalid expected_category '{expected}'. "
                    f"Allowed: {', '.join(sorted(VALID_CATEGORIES))}"
                )
            rows.append(
                {
                    "title": title,
                    "description": description,
                    "expected_category": expected,
                }
            )
    return rows


def evaluate(csv_path: Path, rules_only: bool = False) -> None:
    rows = load_labelled_rows(csv_path)
    if not rows:
        print(f"No labelled tickets found in {csv_path}.")
        print("Add rows with columns: title,description,expected_category and re-run.")
        return

    total = len(rows)
    rule_correct = 0
    rule_mismatches: list[tuple[int, str, str, str]] = []

    ai_correct = 0
    ai_succeeded = 0
    ai_failed = 0
    ai_mismatches: list[tuple[int, str, str, str]] = []

    run_ai = (not rules_only) and bool(config.GROQ_API_KEY.strip())

    for idx, row in enumerate(rows, start=1):
        expected = row["expected_category"]

        # 1. Rule-based evaluation
        rule_pred = triage_with_rules(row["title"], row["description"]).category.value
        if rule_pred == expected:
            rule_correct += 1
        else:
            rule_mismatches.append((idx, row["title"], expected, rule_pred))

        # 2. AI evaluation (tested directly, NOT mixed with fallback)
        if run_ai:
            try:
                ai_pred = triage_with_groq(row["title"], row["description"]).category.value
                ai_succeeded += 1
                if ai_pred == expected:
                    ai_correct += 1
                else:
                    ai_mismatches.append((idx, row["title"], expected, ai_pred))
            except Exception as exc:
                ai_failed += 1
                ai_mismatches.append((idx, row["title"], expected, f"ERROR ({type(exc).__name__})"))

    print(f"\nEvaluated {total} labelled tickets from: {csv_path}")
    print("=" * 60)

    rule_pct = (rule_correct / total) * 100
    print(f"Rule-based Category Accuracy: {rule_correct}/{total} ({rule_pct:.1f}%)")
    if rule_mismatches:
        print("  Rule-based mismatches:")
        for idx, title, expected, pred in rule_mismatches:
            print(f"    Row {idx}: '{title}' | expected={expected} | predicted={pred}")

    print("-" * 60)
    if rules_only:
        print("AI Category Accuracy: skipped (--rules-only flag set).")
    elif not config.GROQ_API_KEY.strip():
        print("AI Category Accuracy: skipped (GROQ_API_KEY is not set in .env).")
    else:
        overall_pct = (ai_correct / total) * 100
        print(f"AI Category Accuracy (all rows, failures=wrong): {ai_correct}/{total} ({overall_pct:.1f}%)")
        if ai_succeeded > 0:
            success_pct = (ai_correct / ai_succeeded) * 100
            print(
                f"AI Category Accuracy (successful calls only):   "
                f"{ai_correct}/{ai_succeeded} ({success_pct:.1f}%)"
            )
        print(f"AI Call Failures: {ai_failed}/{total}")
        if ai_mismatches:
            print("  AI mismatches / errors:")
            for idx, title, expected, pred in ai_mismatches:
                print(f"    Row {idx}: '{title}' | expected={expected} | predicted={pred}")
    print("=" * 60)


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate ticket category accuracy on a CSV.")
    parser.add_argument(
        "--csv",
        type=Path,
        default=PROJECT_ROOT / "scripts" / "labelled_tickets.csv",
        help="Path to CSV with columns: title,description,expected_category",
    )
    parser.add_argument(
        "--rules-only",
        action="store_true",
        help="Evaluate only the keyword-based fallback rules.",
    )
    args = parser.parse_args()
    evaluate(args.csv, rules_only=args.rules_only)


if __name__ == "__main__":
    main()
