#!/usr/bin/env python3
"""Show what is in a table: its columns, how full they are, and their lowest, highest and most common values."""
import argparse
import re
from collections import Counter
from pathlib import Path

from table_common import NUMBER, as_text, read_table  # first, so that the next ones are found
from files_common import say
from video_common import run_each

DATE = re.compile(r"\d{4}-\d\d-\d\d(?:[T ]\d\d:\d\d.*)?")
LONGEST = 40  # characters of a value to show


def short(text):
    """Return a value in one line that is safe to print on a terminal."""
    line = "".join(char if char.isprintable() else " " for char in text)
    return line if len(line) <= LONGEST else line[:LONGEST - 3] + "..."


def plain(number):
    """Return a number without needless digits, such as 12.5 or 1,200."""
    return f"{number:,.2f}".rstrip("0").rstrip(".")


def summarize(values):
    """Return lines about the values in one column, given as text."""
    filled = [value for value in values if value]
    counts = Counter(filled)
    empty = len(values) - len(filled)
    lines = [f"{len(filled):,} filled, {empty:,} empty, {len(counts):,} different"]
    if not filled:
        return lines
    if all(map(NUMBER.fullmatch, filled)):
        numbers = [float(value) for value in filled]
        lines.append(f"numbers from {plain(min(numbers))} to {plain(max(numbers))}, "
                     f"average {plain(sum(numbers) / len(numbers))}, total {plain(sum(numbers))}")
    elif all(map(DATE.fullmatch, filled)):
        lines.append(f"dates from {short(min(filled))} to {short(max(filled))}")
    if len(counts) == 1:
        lines.append(f"always {short(filled[0])}")
    elif len(counts) < len(filled):
        lines.append("most common: " + ", ".join(f"{short(value)} ({count:,})" for value, count in counts.most_common(3)))
    else:
        lines.append(f"such as {short(filled[0])}")
    return lines


def show(path, _args):
    """Print a summary of one file."""
    table = read_table(path)
    say(f"{path}: {len(table.rows):,} rows, {len(table.columns)} columns")
    for index, column in enumerate(table.columns):
        say(f"\n  {short(column)}")
        for line in summarize([as_text(row[index]).strip() for row in table.rows]):
            say(f"    {line}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path, metavar="file", help="one or more CSV, TSV or JSON files")
    parser.set_defaults(output=None)  # run_each expects it, but nothing is saved
    run_each(parser.parse_args(), show)


if __name__ == "__main__":
    main()
