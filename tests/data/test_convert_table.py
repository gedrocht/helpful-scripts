import json
import unittest

from tests.helpers import ScriptTest


class ConvertTableTest(ScriptTest):
    category = "data"

    def convert(self, *args, **options):
        return self.run_script("convert_table.py", *args, **options)

    def read(self, name):
        return (self.dir / name).read_bytes().decode()

    def test_csv_to_json(self):
        self.make({"a.csv": "name,age,code\nAnn,30,007\nBob,,12\n"})
        self.assertIn("2 rows, 3 columns", self.convert("a.csv", "--to", "json"))
        self.assertEqual(json.loads(self.read("a.json")), [{"name": "Ann", "age": "30", "code": "007"},
                                                          {"name": "Bob", "age": "", "code": "12"}])
        self.convert("a.csv", "--to", "json", "--numbers", "--overwrite")
        self.assertEqual(json.loads(self.read("a.json")), [{"name": "Ann", "age": 30, "code": "007"},
                                                          {"name": "Bob", "age": None, "code": "12"}])

    def test_json_to_csv(self):
        self.make({"a.json": '[{"a": 1.5, "b": true}, {"a": null, "b": [1, "\u00e9"]}, {"b": "\\ud800"}]'})
        self.convert("a.json", "-o", "b.csv", "--separator", "semicolon", "--excel")
        self.assertEqual(self.read("b.csv"), '\ufeffa;b\n1.5;true\n;"[1, ""\u00e9""]"\n;?\n')

    def test_only_tables_for_excel_are_marked(self):
        self.make({"a.csv": "x\n1\n"})
        self.convert("a.csv", "--to", "json", "--excel")
        self.assertEqual(self.read("a.json"), '[\n  {"x": "1"}\n]\n')

    def test_markdown(self):
        self.make({"a.tsv": "a\tb\nx|y\t\"1\n2\"\n"})
        self.convert("a.tsv", "--to", "md")
        self.assertEqual(self.read("a.md"), "| a | b |\n| --- | --- |\n| x\\|y | 1<br>2 |\n")

    def test_same_type_gets_another_name(self):
        self.make({"a.csv": "a;b\n1;2\n"})
        self.convert("a.csv", "--to", "csv")
        self.assertEqual(self.read("a-converted.csv"), "a,b\n1,2\n")
        self.assertIn("Skipped a-converted.csv", self.convert("a.csv", "a-converted.csv", "--to", "csv", ok=False))

    def test_separator_can_be_given(self):
        self.make({"a.csv": "a|b,c\n"})
        self.convert("a.csv", "--to", "jsonl", "--input-separator", "bar", ok=False)  # no rows
        self.convert("a.csv", "--to", "json", "--input-separator", "bar")
        self.convert("a.csv", "--to", "tsv", "--input-separator", "bar")
        self.assertEqual((self.read("a.json"), self.read("a.tsv")), ("[]\n", "a\tb,c\n"))

    def test_mistakes_are_explained(self):
        self.make({"a.csv": "a\n1\n", "b.xlsx": "x", "c.json": "{", "d.csv": ""})
        for args, message in ((["a.csv"], "say what to convert it to"), (["a.csv", "-o", "a.csv"], "replace the original"),
                              (["a.csv", "-o", "x.csv", "--to", "json"], "must end in .json"),
                              (["a.csv", "-o", "x.pdf"], "must end in"), (["b.xlsx", "--to", "csv"], "Save it as CSV"),
                              (["c.json", "--to", "csv"], "valid JSON"), (["d.csv", "--to", "json"], "empty"),
                              (["none.csv", "--to", "json"], "file not found"), ([".", "--to", "json"], "folder")):
            with self.subTest(args):
                self.assertIn(message, self.convert(*args, ok=False))
        self.assertEqual(self.names(), ["a.csv", "b.xlsx", "c.json", "d.csv"])


if __name__ == "__main__":
    unittest.main()
