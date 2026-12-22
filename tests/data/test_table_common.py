"""Tests for reading and writing tables."""
import json
import random
import tempfile
import unittest
from pathlib import Path

from tests import helpers  # noqa: F401 makes the scripts importable

from table_common import VideoError, as_numbers, decode, parse_csv, parse_json, read_table, write_table


class CsvTest(unittest.TestCase):
    def test_separators_are_recognized(self):
        for separator in ",;\t|":
            table = parse_csv(f'a{separator}b\n"1,5;x"{separator}2\n')
            self.assertEqual((table.columns, table.rows, table.separator), (["a", "b"], [["1,5;x", "2"]], separator))
        self.assertEqual(parse_csv("name\nAnn; Bob\n").columns, ["name"])
        self.assertEqual(parse_csv("price;note\n1,5;a\n2,5;b\n").columns, ["price", "note"])

    def test_the_line_that_excel_adds(self):
        for first in ("sep=;\r\n", '"sep=;"\n', "SEP=;\n"):
            table = parse_csv(first + "name;price\nann;1,5\n")
            self.assertEqual((table.columns, table.rows, table.separator), (["name", "price"], [["ann", "1,5"]], ";"))
        self.assertEqual(parse_csv("sep=x,b\n1,2\n").columns, ["sep=x", "b"])
        with self.assertRaisesRegex(VideoError, "line 3 isn't"):
            parse_csv('sep=;\na;b\n1;"x"y\n')

    def test_uneven_rows_keep_every_value(self):
        table = parse_csv("a,b\n1\n\n1,2,3\n")
        self.assertEqual((table.columns, table.rows), (["a", "b", "column 3"], [["1", "", ""], ["1", "2", "3"]]))
        self.assertEqual(table.unnamed, {2})

    def test_column_names_are_unique(self):
        self.assertEqual(parse_csv("a,a,,a 2,a\n").columns, ["a", "a 3", "column 3", "a 2", "a 4"])

    def test_broken_files_are_refused(self):
        for text, message in (("", "empty"), ("\n\n", "empty"), ('a,b\n1,"2\n3,4\n', "isn't valid CSV"),
                              ('a,b\n"1"x,2\n', "line 2")):
            with self.subTest(text), self.assertRaisesRegex(VideoError, message):
                parse_csv(text)


class JsonTest(unittest.TestCase):
    def test_missing_values_and_nesting(self):
        table = parse_json('{"page": 1, "tags": ["x"], "items": [{"a": 1}, {"b": [2]}]}')
        self.assertEqual((table.columns, table.rows), (["a", "b"], [[1, None], [None, [2]]]))

    def test_lines(self):
        self.assertEqual(parse_json('{"a": "x\u2028y"}\r\n\n{"a": 2}\n', lines=True).rows, [["x\u2028y"], [2]])
        with self.assertRaisesRegex(VideoError, "line 2"):
            parse_json('{"a": 1}\n{oops}\n', lines=True)

    def test_what_isnt_a_table_is_refused(self):
        for text in ("", "3", "[1, 2]", "[]", "[{}]", '{"a": 1}', '{"a": [{"x": 1}], "b": [{"x": 1}]}', "[" * 100_000):
            with self.subTest(text[:40]), self.assertRaises(VideoError):
                parse_json(text)

    def test_numbers_that_json_doesnt_have(self):
        self.assertEqual(parse_json('[{"a": NaN, "b": 1e999, "c": 1.5}]').rows, [[None, "1e999", 1.5]])


class ValuesTest(unittest.TestCase):
    def test_only_columns_of_plain_numbers_are_converted(self):
        self.assertEqual(as_numbers(["1", " -2.50 ", "", "0"]), [1, -2.5, None, 0])
        for values in (["1", "007"], ["1", "1,5"], ["", ""], ["1234567890123456"], ["1", "\u0661"], ["1e5"], ["+3"]):
            with self.subTest(values):
                self.assertIs(as_numbers(values), values)

    def test_encodings(self):
        for encoding in ("utf-8", "utf-8-sig", "utf-16", "cp1252"):
            with self.subTest(encoding):
                self.assertEqual(decode("naam\nZo\xeb\n".encode(encoding)), "naam\nZo\xeb\n")
        with self.assertRaisesRegex(VideoError, "isn't a text file"):
            decode(b"PK\x03\x04\0\0")


class RoundTripTest(unittest.TestCase):
    def test_nothing_is_lost(self):
        """Any text survives being written and read again, whatever separators, quotes and line ends are in it."""
        rng = random.Random(1)
        with tempfile.TemporaryDirectory() as folder:
            for _ in range(300):
                width = rng.randint(1, 4)
                rows = [["".join(rng.choice("ab ,;\t|\"'\n\r\\\u00e9") for _ in range(rng.randint(0, 5)))
                         for _ in range(width)] for _ in range(rng.randint(1, 5))]
                table = parse_json(json.dumps([dict(zip("wxyz", row)) for row in rows]))
                for kind in (".csv", ".tsv", ".json", ".jsonl"):
                    path = Path(folder, f"t{kind}")
                    write_table(table, path, kind, mark=rng.random() < 0.5)
                    again = read_table(path, "," if kind == ".csv" else None)
                    self.assertEqual((again.columns, again.rows), (table.columns, table.rows), kind)


if __name__ == "__main__":
    unittest.main()
