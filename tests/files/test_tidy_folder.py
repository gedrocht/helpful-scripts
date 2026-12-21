import contextlib
import io
import os
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import ScriptTest, needs_symlinks

import tidy_folder
from tidy_folder import CATEGORIES, plan_moves


class TidyFolderTest(ScriptTest):
    category = "files"

    def test_previews_then_moves_without_overwriting(self):
        self.make({"photo.JPG": "new", "mystery": "x", "Images/photo.JPG": "old"})
        before = self.names()
        self.assertIn("Preview only: 2", self.run_script("tidy_folder.py", self.dir))
        self.assertEqual(self.names(), before)
        self.assertIn("2 file(s) moved", self.run_script("tidy_folder.py", self.dir, "--apply"))
        self.assertEqual(self.names(), ["Images/photo (1).JPG", "Images/photo.JPG", "Other/mystery"])
        self.assertEqual((self.dir / "Images" / "photo.JPG").read_text(), "old")

    def test_a_numbered_name_never_replaces_a_file_in_the_same_run(self):
        # "x.jpg" has to become "x (2).jpg", because "x (1).jpg" is on its way to the same folder.
        self.make({"x (1).jpg": "1", "x.jpg": "2", "Images/x.jpg": "3"})
        self.run_script("tidy_folder.py", self.dir, "--apply")
        self.assertEqual(sorted(p.read_text() for p in (self.dir / "Images").iterdir()), ["1", "2", "3"])

    @needs_symlinks
    def test_never_replaces_a_broken_link(self):
        self.make({"a.jpg": "1", "Images/b.jpg": "2"})
        (self.dir / "Images" / "a.jpg").symlink_to("missing")
        self.assertEqual([new.name for _, new in plan_moves(self.dir)], ["a (1).jpg"])

    def test_unusual_names_do_not_crash_output(self):
        self.make({"\u65e5.jpg": "1"})
        self.run_script("tidy_folder.py", self.dir, "--apply", env={**os.environ, "PYTHONIOENCODING": "cp1252"})
        self.assertEqual(self.names(), ["Images/\u65e5.jpg"])

    def test_every_listed_type_goes_to_its_folder(self):
        expected = {f"x.{ending}": name for name, endings in CATEGORIES.items() for ending in endings.split()}
        self.make(dict.fromkeys(expected, "1"))
        self.assertEqual({old.name: new.parent.name for old, new in plan_moves(self.dir)}, expected)

    def test_a_second_run_changes_nothing(self):
        self.make({"a.pdf": "1", "b.jpg": "2"})
        self.run_script("tidy_folder.py", self.dir, "--apply")
        self.assertIn("0 file(s) moved", self.run_script("tidy_folder.py", self.dir, "--apply"))

    def test_moves_nothing_if_a_file_blocks_a_folder(self):
        self.make({"a.pdf": "1", "Other": "2"})
        self.assertIn("Nothing moved", self.run_script("tidy_folder.py", self.dir, "--apply", ok=False))
        self.assertEqual(self.names(), ["Other", "a.pdf"])

    def test_leaves_unfinished_downloads_and_hidden_files(self):
        self.make({"film.crdownload": "1", "film.PART": "2", ".hidden.jpg": "3", "Desktop.ini": "4"})
        self.assertEqual(plan_moves(self.dir), [])

    @needs_symlinks
    def test_leaves_links(self):
        self.make({"folder/real.jpg": "1"})
        (self.dir / "link.jpg").symlink_to("folder/real.jpg")
        (self.dir / "broken.jpg").symlink_to("missing")
        self.assertEqual(plan_moves(self.dir), [])

    def test_source_must_be_a_folder(self):
        self.assertIn("not a folder", self.run_script("tidy_folder.py", "missing", ok=False))

    def test_says_how_far_it_got_if_a_move_fails(self):
        self.make({"a.jpg": "1", "b.jpg": "2"})
        rename = Path.rename

        def fail_on_second(old, new):
            if old.name == "b.jpg":
                raise OSError("disk trouble")
            return rename(old, new)

        output = io.TextIOWrapper(io.BytesIO())
        with mock.patch.object(Path, "rename", fail_on_second), contextlib.redirect_stdout(output), \
                mock.patch("sys.argv", ["tidy_folder.py", str(self.dir), "--apply"]), \
                self.assertRaisesRegex(SystemExit, "after moving 1 of 2 .*disk trouble"):
            tidy_folder.main()
        self.assertEqual(self.names(), ["Images/a.jpg", "b.jpg"])


    def test_an_empty_folder_name_is_not_the_current_folder(self):
        self.make({"run.sh": "1"})
        self.assertIn("name is empty", self.run_script("tidy_folder.py", "", "--apply", ok=False))
        self.assertEqual(self.names(), ["run.sh"])

    def test_refuses_the_top_folder_of_a_disk(self):
        self.assertIn("top folder", self.run_script("tidy_folder.py", self.dir.anchor, ok=False))

    def test_a_numbered_name_is_never_too_long(self):
        name = "n" * 246 + ".jpg"
        self.make({name: "new", f"Images/{name}": "old", "z.jpg": "1"})
        self.run_script("tidy_folder.py", self.dir, "--apply")
        self.assertEqual(len(self.names()), 3)
        self.assertEqual({name.split("/")[0] for name in self.names()}, {"Images"})
        self.assertLessEqual(max(map(len, os.listdir(self.dir / "Images"))), 255)

    def test_server_keys_are_not_presentations(self):
        self.make({"server.key": "1"})
        self.assertEqual([new.parent.name for _, new in plan_moves(self.dir)], ["Other"])

    def test_only_says_that_nothing_was_moved_if_that_is_so(self):
        self.make({"a": "1"})
        planner = "plan_moves"
        for name, message in ((planner, "Stopped. Nothing moved."), ("carry_out", "Stopped.")):
            with self.subTest(name), mock.patch.object(tidy_folder, name, side_effect=KeyboardInterrupt), \
                    mock.patch("sys.argv", ["tidy_folder.py", str(self.dir), "--apply"]), \
                    mock.patch("files_common.signal.signal"), \
                    contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO())), self.assertRaises(SystemExit) as caught:
                tidy_folder.main()
            self.assertEqual(caught.exception.code, message)


if __name__ == "__main__":
    unittest.main()
