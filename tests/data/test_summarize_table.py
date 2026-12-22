import subprocess
import sys
import unittest

from tests.helpers import SCRIPTS, ScriptTest


class SummarizeTableTest(ScriptTest):
    category = "data"

    def test_every_kind_of_column(self):
        self.make({"a.csv": "n,day,name,same,none\n1,2021-01-02,Ann,x,\n1000.50,2020-12-31 10:00,Bob,x,\n,2021-05-01,Ann,x,\n"})
        self.assertEqual(self.run_script("summarize_table.py", "a.csv"), """\
a.csv: 3 rows, 5 columns

  n
    2 filled, 1 empty, 2 different
    numbers from 1 to 1,000.5, average 500.75, total 1,001.5
    such as 1

  day
    3 filled, 0 empty, 3 different
    dates from 2020-12-31 10:00 to 2021-05-01
    such as 2021-01-02

  name
    3 filled, 0 empty, 2 different
    most common: Ann (2), Bob (1)

  same
    3 filled, 0 empty, 1 different
    always x

  none
    0 filled, 3 empty, 0 different
""")

    def test_values_cant_control_the_terminal(self):
        self.make({"a.csv": f"a\n\x1b[2J{'x' * 100}\n"})
        text = self.run_script("summarize_table.py", "a.csv")
        self.assertNotIn("\x1b", text)
        self.assertIn("xxx...", text)

    def test_one_bad_file_doesnt_stop_the_rest(self):
        self.make({"a.csv": "", "b.csv": "x\n1\n"})
        text = self.run_script("summarize_table.py", "a.csv", "b.csv", ok=False)
        self.assertIn("this file is empty", text)
        self.assertIn("b.csv: 1 rows", text)

    def test_nobody_reads_the_output(self):
        self.make({"a.csv": ",".join(f"c{i}" for i in range(3000)) + "\n"})
        process = subprocess.Popen([sys.executable, str(SCRIPTS / "data" / "summarize_table.py"), str(self.dir / "a.csv")],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        process.stdout.readline()
        process.stdout.close()
        self.assertEqual(process.stderr.read(), b"")
        process.stderr.close()
        self.assertEqual(process.wait(), 0)


if __name__ == "__main__":
    unittest.main()
