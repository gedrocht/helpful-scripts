"""Tests for the list of scripts that the web app draws its forms from."""
import ast
import json
import subprocess
import sys
import unittest

from tests.helpers import ROOT, SCRIPTS

WEBAPP = ROOT / "webapp"
sys.path.insert(0, str(WEBAPP))

import server


class DescribeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        result = subprocess.run([sys.executable, str(WEBAPP / "describe.py")], check=True, stdout=subprocess.PIPE)
        cls.scripts = {script["id"]: script for script in json.loads(result.stdout.decode())}

    def kinds(self, *kinds):
        return {f"{name}.{option['name']}" for name, script in self.scripts.items() for option in script["options"]
                if option["kind"] in kinds}

    def option(self, script, name):
        return next(option for option in self.scripts[script]["options"] if option["name"] == name)

    def test_every_script_is_listed(self):
        paths = [path for path in SCRIPTS.glob("*/*.py") if not path.stem.endswith("_common")]
        self.assertEqual({(path.parent.name, path.stem) for path in paths},
                         {(script["category"], script["id"]) for script in self.scripts.values()})
        for script in self.scripts.values():
            self.assertTrue(script["summary"])

    def test_no_path_counts_as_text(self):
        # The web app checks paths, but passes text on as it is. If a new option fails this test and it takes a file or
        # folder, teach describe.kind_of about it. Add it here only if it is really just text.
        self.assertEqual(self.kinds("text"), {"bulk_rename.find", "bulk_rename.replace", "prune_backups.name",
                                              "check_server.service", "clean_table.unique", "clean_table.sort",
                                              "clean_table.column", "trim_video.remove", "add_captions.text",
                                              "add_captions.language", "add_watermark.text"})

    def test_paths_are_recognized(self):
        self.assertEqual(self.kinds("folder", "new_folder", "any"), {
            "backup_folder.source", "backup_folder.destination", "bulk_rename.folder", "find_duplicates.folder",
            "prune_backups.folder", "tidy_folder.folder", "sort_photos.source", "sort_photos.destination",
            "find_space.folder", "check_videos.paths", "compare_folders.first",
            "compare_folders.second", "verify_files.folder"})
        # One of these is a file or a folder to look at, and the others are folders that don't have to exist yet.
        self.assertEqual(self.kinds("any"), {"check_videos.paths"})
        with_output = {name for name, script in self.scripts.items()
                       if any(option["name"] == "output" for option in script["options"])}
        self.assertEqual(self.kinds("save"), {f"{name}.output" for name in with_output})
        self.assertEqual({name.split(".")[0] for name in self.kinds("file")}, {*with_output, "summarize_table"})

    def test_details_of_options(self):
        fps = self.option("video_to_gif", "fps")
        self.assertEqual((fps["kind"], fps["min"], fps["max"], fps["whole"], fps["default"]), ("number", 1, 50, True, 12))
        self.assertEqual(self.option("trim_video", "end")["kind"], "time")
        self.assertEqual(self.option("clean_audio", "hum")["choices"], ["50", "60"])
        effect = self.option("video_effects", "effect")
        self.assertEqual(set(effect["meanings"]), set(effect["choices"]))
        self.assertEqual(self.scripts["video_effects"]["note"], "")
        self.assertEqual(self.option("video_effects", "strength")["max"], 100)
        self.assertTrue(self.option("check_server", "service")["repeat"])
        self.assertTrue(self.option("find_space", "folder")["required"])  # its default is the whole disk
        every, parts = self.option("split_audio", "every"), self.option("split_audio", "parts")
        self.assertEqual((every["group"], every["group_required"]), (parts["group"], True))
        self.assertIsNotNone(every["group"])
        output = self.option("split_audio", "output")
        self.assertEqual((output["group"], output["group_required"], output["default"]), (None, False, None))

    def test_previews_can_be_recognized(self):
        for name, script in self.scripts.items():
            if any(option["name"] == "apply" for option in script["options"]):
                with self.subTest(name):
                    path = SCRIPTS / script["category"] / f"{name}.py"
                    self.assertIn('f"Preview only: {', path.read_text(encoding="utf-8"))

    def test_the_web_app_follows_the_rules_for_scripts(self):
        for path in WEBAPP.glob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"), feature_version=(3, 8))
            for node in [tree, *(node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)), *tree.body]:
                if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)):
                    with self.subTest(path.name, name=getattr(node, "name", "the file")):
                        self.assertTrue(getattr(node, "name", "") == "main" or ast.get_docstring(node))

    def test_path_kinds_match_the_server(self):
        self.assertEqual(server.PATH_KINDS, {"file", "folder", "new_folder", "any", "save"})


if __name__ == "__main__":
    unittest.main()
