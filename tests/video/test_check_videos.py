import unittest

from tests.helpers import lock, needs_locks
from tests.video.media import VideoScriptTest, ffmpeg


class CheckVideosTest(VideoScriptTest):
    def long(self, name):
        """Make a 30 second video with sound."""
        path = self.dir / name
        ffmpeg("-stream_loop", 4, "-i", self.clip, "-t", 30, "-c", "copy", path)
        return path

    def cut(self, path, share=0.6):
        """Cut off the end of a file, as a stopped copy does."""
        data = path.read_bytes()
        path.write_bytes(data[:int(len(data) * share)])
        return path

    def test_good_videos(self):
        self.long("a.mkv")
        self.long("b.ts")
        for quick in ([], ["--quick"]):
            text = self.run_script("check_videos.py", self.clip, self.silent, self.dir, "--all", *quick)
            self.assertEqual(text.count("ok "), 4)
            self.assertIn("4 video(s) checked, 0 damaged", text)

    def test_cut_off_videos(self):
        quick_start = self.dir / "fast.mp4"
        ffmpeg("-i", self.long("a.mp4"), "-c", "copy", "-movflags", "+faststart", quick_start)
        for path in (self.cut(quick_start), self.cut(self.long("b.mkv")), self.cut(self.dir / "a.mp4")):
            for quick in ([], ["--quick"]):
                with self.subTest(path.name, quick=quick):
                    self.assertIn(f"DAMAGED {path}", self.run_script("check_videos.py", path, *quick, ok=False))

    def test_damage_in_the_middle(self):
        path = self.long("a.mp4")
        data = bytearray(path.read_bytes())
        middle = len(data) // 2
        data[middle:middle + 20000] = b"\x55" * 20000
        path.write_bytes(data)
        self.assertIn("DAMAGED", self.run_script("check_videos.py", path, ok=False))

    def test_long_subtitles_are_not_damage(self):
        (self.dir / "a.srt").write_text("1\n00:00:01,000 --> 00:00:59,000\nHello\n")
        path = self.dir / "a.mkv"
        ffmpeg("-i", self.clip, "-i", self.dir / "a.srt", "-c", "copy", "-c:s", "srt", path)
        self.run_script("check_videos.py", path)

    def test_folders(self):
        self.make({"sub/empty.mp4": "", "sub/notes.txt": "x", ".hidden/bad.mp4": "x"})
        text = self.run_script("check_videos.py", self.dir, ok=False)
        self.assertIn("1 video(s) checked, 1 damaged", text)

    def test_sound_only(self):
        self.assertIn("no video", self.run_script("check_videos.py", self.tone, ok=False))

    @needs_locks
    def test_a_locked_video_is_not_called_damaged(self):
        path = self.long("a.mkv")
        unlock = lock(path)
        try:
            text = self.run_script("check_videos.py", path, ok=False)
        finally:
            unlock()
        self.assertIn(f"SKIPPED {path}: you don't have permission", text)
        self.assertIn("0 damaged, 1 could not be checked", text)

    def test_wrong_paths(self):
        self.make({"notes.txt": "just text\n" * 50})
        self.assertIn("SKIPPED notes.txt", self.run_script("check_videos.py", "notes.txt", ok=False))
        self.assertIn("empty", self.run_script("check_videos.py", "", ok=False))
        self.assertIn("not found", self.run_script("check_videos.py", "missing", ok=False))
        self.assertIn("no videos", self.run_script("check_videos.py", self.dir, ok=False))


if __name__ == "__main__":
    unittest.main()
