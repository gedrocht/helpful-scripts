"""Shared helpers for the data scripts. Not meant to be run by itself.

Reads and writes tables as CSV, TSV, JSON and JSON Lines. A table is held in memory as a whole.
"""
import codecs
import csv
import io
import itertools
import json
import math
import re
import sys
from pathlib import Path

# The data scripts save files the same way as the video ones: never over the original, and only when complete.
sys.path[:0] = [str(Path(__file__).resolve().parent.parent / folder) for folder in ("video", "files")]

from video_common import VideoError, note

SEPARATORS = {"comma": ",", "semicolon": ";", "tab": "\t", "bar": "|"}
READABLE = (".csv", ".tsv", ".json", ".jsonl", ".ndjson")
NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?")
# More digits than this can't be kept exactly by most programs that read JSON, and are usually a code.
MOST_DIGITS = 15

# Python refuses cells over 131,072 characters by default. This is the most that Windows accepts.
csv.field_size_limit(2 ** 31 - 1)


class Table:
    """Column names, and rows that are lists with one value for each column.

    Values from CSV are always text. Those from JSON can be anything that JSON has, and None where one is missing.
    """

    def __init__(self, columns, rows, unnamed=(), separator=","):
        """unnamed holds the positions of columns that had no name in the file. separator is what the file used."""
        self.columns, self.rows, self.unnamed, self.separator = columns, rows, set(unnamed), separator

    def position(self, name):
        """Return where a column is. Capitals only matter if they tell two columns apart. Raise VideoError if unknown."""
        if name in self.columns:
            return self.columns.index(name)
        close = [index for index, column in enumerate(self.columns) if column.casefold() == name.casefold()]
        if len(close) != 1:
            raise VideoError(f"there is no column {name}. The columns are: {', '.join(self.columns)}")
        return close[0]


def as_text(value):
    """Return a value as it is written in a CSV file."""
    if value is None:
        return ""
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def as_numbers(values):
    """Return the values of a column as numbers, or unchanged if one of them isn't written like a number.

    Codes such as 007, +31612345678 and long card numbers aren't, because they would lose digits. Empty values in a
    column of numbers become None.
    """
    texts = [as_text(value).strip() for value in values]
    if not any(texts) or any(text and (not NUMBER.fullmatch(text) or sum(map(str.isdigit, text)) > MOST_DIGITS)
                             for text in texts):
        return values
    return [None if not text else float(text) if "." in text else int(text) for text in texts]


def decode(data):
    """Return the text in a file. Files from old Windows programs are recognized by not being UTF-8."""
    for mark, encoding in ((codecs.BOM_UTF8, "utf-8-sig"), (codecs.BOM_UTF16_LE, "utf-16"), (codecs.BOM_UTF16_BE, "utf-16")):
        if data.startswith(mark):
            return data.decode(encoding, "replace")
    if b"\0" in data:
        raise VideoError("this isn't a text file")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        note("Note: this file isn't UTF-8, so it was read as Windows text. Check letters with accents in the result.")
        return data.decode("cp1252", "replace")


def guess_separator(text):
    """Return the separator that splits the first rows most evenly."""
    best, choice = (0, 1), ","
    for separator in SEPARATORS.values():
        rows = csv.reader(io.StringIO(text, newline=""), delimiter=separator)
        widths = [len(row) for row in itertools.islice(filter(None, rows), 20)]
        if widths and widths[0] > 1:
            score = widths.count(widths[0]) / len(widths), widths[0]
            if score > best:
                best, choice = score, separator
    return choice


def unique(names):
    """Return the names with empty ones filled in and a number added to those that are used twice."""
    result, taken = [], {name for name in names if name}
    seen = set()
    for index, name in enumerate(names, 1):
        new, number = name or f"column {index}", 2
        while new in seen or (new != name and new in taken):
            new, number = f"{name or f'column {index}'} {number}", number + 1
        seen.add(new)
        result.append(new)
    return result


def parse_csv(text, separator=None):
    """Return the Table in a CSV text. The first row holds the column names, and blank lines are skipped."""
    # Excel can begin a file with a line such as "sep=;", which says what is between the columns.
    skipped = 0
    if marked := re.match(r'"?sep=([^\r\n"])"?\r?\n', text, re.I):
        separator, text = separator or marked[1], text[marked.end():]
        skipped = 1
    # strict, because a quote that is never closed would otherwise swallow the rest of the file.
    separator = separator or guess_separator(text)
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=separator, strict=True)
    try:
        rows = [row for row in reader if row]
    except csv.Error as error:
        raise VideoError(f"line {reader.line_num + skipped} isn't valid CSV: {error}") from None
    if not rows:
        raise VideoError("this file is empty")
    width = max(map(len, rows))
    names = [name.strip() for name in rows[0]] + [""] * (width - len(rows[0]))
    return Table(unique(names), [row + [""] * (width - len(row)) for row in rows[1:]],
                 [index for index, name in enumerate(names) if not name], separator)


def parse_real(text):
    """Read a JSON number with a fraction. One that is too big for Python stays text."""
    value = float(text)
    return value if math.isfinite(value) else text


def parse_json(text, lines=False):
    """Return the Table in a JSON text, which has to be a list of objects, or one object on each line."""
    options = {"parse_float": parse_real, "parse_constant": lambda name: None}  # NaN isn't valid JSON
    number = None
    try:
        if lines:
            records = []
            # Not splitlines, which also splits at characters that JSON allows inside a text.
            for number, line in enumerate(text.split("\n"), 1):  # noqa: B007 the message below uses it
                if line.strip():
                    records.append(json.loads(line, **options))
        else:
            records = json.loads(text, **options)
    except (ValueError, RecursionError) as error:
        where = f"line {number} isn't" if lines else "this isn't"
        raise VideoError(f"{where} valid JSON: {error}") from None
    if isinstance(records, dict):
        # Many programs put the list inside an object, next to details such as a page number.
        lists = [value for value in records.values() if isinstance(value, list) and value and isinstance(value[0], dict)]
        records = lists[0] if len(lists) == 1 else None
    if not isinstance(records, list) or not all(isinstance(record, dict) for record in records):
        raise VideoError("this JSON isn't a table. It has to be a list of objects, such as [{\"name\": \"Ann\"}]")
    columns = list(dict.fromkeys(name for record in records for name in record))
    if not columns:
        raise VideoError("there are no rows in this file")
    return Table(columns, [[record.get(name) for name in columns] for record in records])


def read_table(path, separator=None):
    """Return the Table in a file. Raise VideoError if there is none. The type is decided by the file's extension."""
    if not path.is_file():
        raise VideoError("this is a folder" if path.is_dir() else "file not found")
    kind = path.suffix.lower()
    if kind not in READABLE:
        hint = ". Save it as CSV in your spreadsheet program first" if kind in (".xlsx", ".xls", ".ods") else ""
        raise VideoError(f"can't read {kind or 'files without an extension'}, only {', '.join(READABLE)}{hint}")
    text = decode(path.read_bytes())
    if kind in (".csv", ".tsv"):
        return parse_csv(text, separator or ("\t" if kind == ".tsv" else None))
    return parse_json(text, lines=kind != ".json")


def write_table(table, path, kind, separator=",", mark=False):
    """Save a table as kind, which is an extension such as ".csv". mark adds the sign that makes Excel see UTF-8.

    Only CSV and TSV get that mark, because many programs refuse JSON that has it.
    """
    if kind == ".md":
        rows = [[re.sub(r"\r\n?|\n", "<br>", as_text(value)).replace("|", "\\|") for value in row]
                for row in [table.columns, *table.rows]]
        rows.insert(1, ["---"] * len(table.columns))
        lines = [f"| {' | '.join(row)} |" for row in rows]
    elif kind in (".csv", ".tsv"):
        text = io.StringIO(newline="")
        rows = [table.columns, *([as_text(value) for value in row] for row in table.rows)]
        # Python 3.8 forgets to put quotes around a \r by itself, and would read it back as the end of the row.
        quoting = csv.QUOTE_ALL if any("\r" in value for row in rows for value in row) else csv.QUOTE_MINIMAL
        csv.writer(text, delimiter="\t" if kind == ".tsv" else separator, lineterminator="\n",
                   quoting=quoting).writerows(rows)
        lines = [text.getvalue()[:-1]]
    else:
        lines = [json.dumps(dict(zip(table.columns, row)), ensure_ascii=False) for row in table.rows]
        if kind == ".json":
            lines = ["[", ",\n".join(f"  {line}" for line in lines), "]"] if lines else ["[]"]
        elif not lines:
            raise VideoError("there are no rows to save")
    # JSON can contain halves of characters, which no file can hold.
    with open(path, "w", encoding="utf-8-sig" if mark and kind in (".csv", ".tsv") else "utf-8", errors="replace", newline="") as file:
        file.write("\n".join(lines) + "\n")
