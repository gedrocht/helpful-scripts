import unittest

from tests.helpers import ScriptTest


class CleanTableTest(ScriptTest):
    category = "data"

    def clean(self, *args, text=None, ok=True):
        """Clean a.csv and return the result, or the message if it should fail."""
        if text:
            self.make({"a.csv": text})
        printed = self.run_script("clean_table.py", "a.csv", "--overwrite", *args, ok=ok)
        return (self.dir / "a-clean.csv").read_bytes().decode() if ok else printed

    def test_removes_repeats_empty_rows_and_spaces(self):
        text = "name;x;\n Ann ;1;\nAnn;1;\n; ;\n\nann;1;\n"
        self.assertEqual(self.clean(text=text), "name;x\nAnn;1\nann;1\n")
        self.assertEqual((self.dir / "a.csv").read_bytes().decode(), text)
        self.assertIn("(2 rows kept, 1 duplicate and 1 empty rows removed)",
                      self.run_script("clean_table.py", "a.csv", "--overwrite"))
        self.assertEqual(self.clean("--keep-duplicates"), "name;x\nAnn;1\nAnn;1\nann;1\n")

    def test_columns_with_a_name_or_a_value_stay(self):
        self.assertEqual(self.clean(text="a,b,,\n1,,,x\n"), "a,b,column 4\n1,,x\n")

    def test_one_row_for_each_value(self):
        self.assertEqual(self.clean("--unique", "MAIL", text="mail,n\nx,1\n,2\nx,3\n,4\n"), "mail,n\nx,1\n,2\n,4\n")

    def test_sorting(self):
        text = "v\n10\nb\n\"\"\n9\nA\n-1.5\n"
        self.assertEqual(self.clean("--sort", "v", text="n,v\n1,10\n2,b\n3,\n4,9\n5,A\n6,-1.5\n"),
                         "n,v\n6,-1.5\n4,9\n1,10\n5,A\n2,b\n3,\n")
        self.assertEqual(self.clean("--sort", "v", "--descending", text=text), "v\nb\nA\n10\n9\n-1.5\n")

    def test_choosing_columns(self):
        self.assertEqual(self.clean("--column", "c", "--column", "a", text="a,b,c\n1,2,3\n"), "c,a\n3,1\n")

    def test_json_keeps_its_kinds_of_values(self):
        self.make({"b.json": '[{"a": 1, "b": " x"}, {"a": 1, "b": "x"}, {"a": null, "b": false}]'})
        self.run_script("clean_table.py", "b.json")
        self.assertEqual((self.dir / "b-clean.json").read_text(),
                         '[\n  {"a": 1, "b": "x"},\n  {"a": null, "b": false}\n]\n')

    def test_json_values_of_another_kind_arent_repeats(self):
        self.make({"b.json": '[{"a": 1}, {"a": "1"}, {"a": 1}, {"a": true}, {"a": "true"}]'})
        self.assertIn("(4 rows kept", self.run_script("clean_table.py", "b.json"))
        self.assertIn("(4 rows kept", self.run_script("clean_table.py", "b.json", "--unique", "a", "--overwrite"))

    def test_mistakes_are_explained(self):
        self.make({"a.csv": "a,b,B\n1,2,3\n"})
        for args, message in ((["--sort", "c"], "The columns are: a, b, B"), (["--sort", ""], "no column"),
                              (["--column", "a", "--column", "A"], "twice"), (["--descending"], "needs --sort"),
                              (["-o", "x.json"], "must end in .csv")):
            with self.subTest(args):
                self.assertIn(message, self.clean(*args, ok=False))
        self.assertEqual(self.names(), ["a.csv"])


if __name__ == "__main__":
    unittest.main()
