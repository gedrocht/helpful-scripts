#!/usr/bin/env python3
"""Convert tables between CSV, TSV and JSON, or into a Markdown table."""
import argparse

from table_common import SEPARATORS, as_numbers, read_table, write_table  # first, so that the next one is found
from video_common import VideoError, add_file_arguments, choose_output, run_each, safe_output

TYPES = ("csv", "tsv", "json", "jsonl", "md")


def output_type(args):
    """Return the extension of the result, from --to or the name in --output. Raise VideoError if they disagree."""
    named = args.output.suffix.lower() if args.output and not args.output.is_dir() else ""
    if named and (named[1:] not in TYPES or args.to and named != f".{args.to}"):
        raise VideoError(f"the output name must end in .{args.to or ', .'.join(TYPES)}")
    if not named and not args.to:
        raise VideoError(f"say what to convert it to, with --to {', '.join(TYPES)}")
    return named or f".{args.to}"


def convert(path, args):
    """Convert one file."""
    kind = output_type(args)
    table = read_table(path, SEPARATORS.get(args.input_separator))
    if args.numbers:
        table.rows = list(zip(*map(as_numbers, zip(*table.rows))))
    label = "-converted" if path.suffix.lower() == kind else ""
    target = choose_output(path, args.output, label, kind)
    with safe_output(target, args.inputs, args.overwrite) as partial:
        write_table(table, partial, kind, SEPARATORS[args.separator], args.excel)
    print(f"{target} ({len(table.rows):,} rows, {len(table.columns)} columns)", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_file_arguments(parser)
    parser.add_argument("--to", choices=TYPES, help="type of the result; not needed if the name of the output file shows it")
    parser.add_argument("--numbers", action="store_true",
                        help="in JSON, write columns with only numbers as numbers (codes such as 007 stay text)")
    parser.add_argument("--separator", choices=SEPARATORS, default="comma",
                        help="what goes between the columns of a CSV result (default: comma)")
    parser.add_argument("--input-separator", choices=SEPARATORS,
                        help="what is between the columns of the original, if it is recognized wrongly")
    parser.add_argument("--excel", action="store_true", help="mark a CSV result so that Excel shows accents correctly")
    run_each(parser.parse_args(), convert, label="-converted")


if __name__ == "__main__":
    main()
