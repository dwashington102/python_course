#!/usr/bin/env python3

"""
Group rows of an 8-column CSV by column 2 and sum dollar amounts from column 8.
Format of the CSV file:
12/15/2026,Dividend,Dividend,VANG US GROWTH ADM,ROTH 401(K) SAVINGS,You,53.17,6910.02
12/15/2026,Dividend,Dividend,VANG US GROWTH ADM,BEFORE-TAX SAVINGS,You,101.586,13202.06
12/15/2026,Dividend,Dividend,VANG US GROWTH ADM,IBM AUTOMATIC CONTRIBS,Employer,27.93,3629.74
12/15/2026,Dividend,Dividend,VANG US GROWTH ADM,IBM MATCH CONTRIBS,Employer,86.807,11281.37
"""

import argparse
from collections import defaultdict
import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path
import sys


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Group CSV rows by column 2 and total column 8 dollar amounts."
    )
    parser.add_argument(
        "-f",
        "--file",
        dest="filename",
        help="Path to the CSV file.",
    )
    return parser.parse_args()


def resolve_file(cli_file: str | None) -> Path:
    raw = cli_file.strip() if cli_file else input("Enter the path and csv filename: ").strip()
    if not raw:
        print("No filename provided.", file=sys.stderr)
        sys.exit(1)

    path = Path(raw).expanduser()
    if not path.is_file():
        print(f"File not found: {path}", file=sys.stderr)
        sys.exit(1)
    return path


def parse_decimal(raw_amount: str) -> Decimal:
    cleaned = raw_amount.strip().replace("$", "").replace(",", "")
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = "-" + cleaned[1:-1].strip()
    return Decimal(cleaned)


def summarize_csv(csv_path: Path) -> tuple[dict[str, Decimal], dict[str, int]]:
    totals: dict[str, Decimal] = defaultdict(Decimal)
    counts: dict[str, int] = defaultdict(int)

    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle, delimiter=",")
        for line_num, row in enumerate(reader, start=1):
            if not row or all(not cell.strip() for cell in row):
                continue
            if len(row) < 8:
                print(
                    f"Warning: line {line_num} has {len(row)} columns (expected 8); skipped.",
                    file=sys.stderr,
                )
                continue

            group = row[1].strip()
            try:
                amount = parse_decimal(row[7])
            except InvalidOperation:
                print(
                    f"Warning: line {line_num} has non-numeric column 8 ({row[7]!r}); skipped.",
                    file=sys.stderr,
                )
                continue

            totals[group] += amount
            counts[group] += 1

    return totals, counts


def main() -> None:
    args = parse_args()
    try:
        csv_path = resolve_file(args.filename)
        totals, counts = summarize_csv(csv_path)
    except KeyboardInterrupt:
        print("\nUser terminate request received")
        sys.exit(0)

    print(f"{'Group':<25} {'Rows':>6} {'Total':>16}")
    print("-" * 49)
    net_total = Decimal("0")
    for group in sorted(totals, key=lambda k: totals[k], reverse=True):
        total = totals[group]
        net_total += total
        print(f"{group:<25} {counts[group]:>6} {total:>15,.2f}$" if False else f"{group:<25} {counts[group]:>6} ${total:>14,.2f}")
    print("-" * 49)
    print(f"{'Net Total':<25} {sum(counts.values()):>6} ${net_total:>14,.2f}")


if __name__ == "__main__":
    main()
