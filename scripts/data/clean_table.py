#!/usr/bin/env python3
"""Tidy up tables: remove duplicate and empty rows and stray spaces, sort them, or keep only some columns."""
import argparse

from table_common import NUMBER, Table, as_text, read_table, write_table  # first, so that the next one is found
from video_common import VideoError, add_file_arguments, choose_output, require_type, run_each, safe_output


def trim(table):
    """Return the table without spaces around values, and without columns that have neither a name nor a value."""
    rows = [[value.strip() if isinstance(value, str) else value for value in row] for row in table.rows]
    used = [index for index in range(len(table.columns))
            if index not in table.unnamed or any(as_text(row[index]) for row in rows)]
    return Table([table.columns[index] for index in used], [[row[index] for index in used] for row in rows],
                 separator=table.separator)


def without_repeats(rows, position=None):
    """Return the rows without those that came before, as a whole or by the value in one column.

    Rows without a value in that column are all kept, because nothing says that they are the same.
    """
    seen, kept = set(), []
    for row in rows:
        # In JSON, 1 and "1" aren't the same. An empty text and a missing value are, because in CSV nothing tells them apart.
        key = [(as_text(value), bool(value) and isinstance(value, str)) for value in row]
        key = tuple(key) if position is None else key[position]
        if key == ("", False) or key not in seen:
            seen.add(key)
            kept.append(row)
    return kept


def sort_key(value):
    """Order numbers by size and before text, and text without looking at capitals."""
    text = as_text(value)
    return (0, float(text), "") if NUMBER.fullmatch(text) else (1, 0, text.casefold())


def sort_rows(rows, position, descending):
    """Return the rows in order of one column. Rows without a value there come last either way."""
    filled = [row for row in rows if as_text(row[position])]
    empty = [row for row in rows if not as_text(row[position])]
    return sorted(filled, key=lambda row: sort_key(row[position]), reverse=descending) + empty


def clean(path, args):
    """Clean one file."""
    table = trim(read_table(path))
    before = len(table.rows)
    rows = [row for row in table.rows if any(map(as_text, row))]
    empty = before - len(rows)
    if not args.keep_duplicates:
        rows = without_repeats(rows)
    if args.unique is not None:
        rows = without_repeats(rows, table.position(args.unique))
    repeated = before - empty - len(rows)
    if args.sort is not None:
        rows = sort_rows(rows, table.position(args.sort), args.descending)
    columns = [table.position(name) for name in args.column] or range(len(table.columns))
    if len(set(columns)) < len(columns):
        raise VideoError("a column is listed twice")
    result = Table([table.columns[index] for index in columns], [[row[index] for index in columns] for row in rows])

    kind = path.suffix.lower()
    target = choose_output(path, args.output, "-clean", path.suffix)
    require_type(target, kind)
    with safe_output(target, args.inputs, args.overwrite) as partial:
        write_table(result, partial, kind, table.separator)
    print(f"{target} ({len(rows):,} rows kept, {repeated:,} duplicate and {empty:,} empty rows removed)", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_file_arguments(parser)
    parser.add_argument("--unique", metavar="COLUMN",
                        help="keep only the first row for each value in this column, such as an email address")
    parser.add_argument("--keep-duplicates", action="store_true", help="keep rows that are exactly the same")
    parser.add_argument("--sort", metavar="COLUMN", help="sort the rows by this column")
    parser.add_argument("--descending", action="store_true", help="start with the highest when sorting")
    parser.add_argument("--column", action="append", default=[], metavar="COLUMN",
                        help="keep only this column; can be repeated")
    args = parser.parse_args()
    if args.descending and args.sort is None:
        parser.error("--descending needs --sort")
    run_each(args, clean, label="-clean")


if __name__ == "__main__":
    main()
