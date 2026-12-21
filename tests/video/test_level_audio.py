import subprocess
import unittest

from tests.video.media import VideoScriptTest, ffmpeg, ffmpeg_says, mean_volume, probe


class LevelAudioTest(VideoScriptTest):
    def test_level_audio_narrows_the_gap_and_keeps_the_picture(self):
        gaps = [self.loudness_gap(self.clip)]
        for strength in ("light", "medium", "strong"):
            out = self.dir / f"{strength}.mp4"
            self.run_script("level_audio.py", self.clip, "--strength", strength, "-o", out)
            gaps.append(self.loudness_gap(out))
        self.assertEqual(gaps, sorted(gaps, reverse=True))
        self.assertLess(gaps[3], gaps[0] / 2)
        frames = [subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-map", "0:v", "-c", "copy", "-f", "md5", "-"],
                                 stdout=subprocess.PIPE).stdout for p in (self.clip, out)]
        self.assertEqual(*frames)

    def test_level_audio_reaches_the_loudness_for_mono_stereo_and_surround(self):
        for channels in (1, 2, 6):
            for loudness in (-23, -16):
                with self.subTest(channels=channels, loudness=loudness):
                    source = self.dir / f"{channels}.mkv"
                    ffmpeg("-f", "lavfi", "-i", "anoisesrc=color=pink:d=20:seed=1,"
                           "volume='if(lt(mod(t,8),4),0.03,0.2)':eval=frame", "-ac", channels, "-c:a", "pcm_s16le", source)
                    self.run_script("level_audio.py", source, "--loudness", loudness, "--overwrite")
                    text = ffmpeg_says("-i", self.dir / f"{channels}-leveled.mkv", "-af", "ebur128")
                    self.assertAlmostEqual(float(text.split("I:")[-1].split("LUFS")[0]), loudness, delta=1.5)

    def test_level_audio_with_a_silent_track(self):
        source = self.dir / "two.mkv"
        ffmpeg("-i", self.clip, "-f", "lavfi", "-t", 6, "-i", "anullsrc", "-map", 0, "-map", 1, "-c:v", "copy", source)
        self.assertIn("track 2 is silent", self.run_script("level_audio.py", source))
        self.assertEqual(probe(self.dir / "two-leveled.mkv")["kinds"], ["video", "audio", "audio"])

    def test_level_audio_keeps_cover_art(self):
        ffmpeg("-f", "lavfi", "-i", "color=red:s=64x64", "-frames:v", 1, self.dir / "cover.png")
        for ending in ("mp3", "m4a", "flac"):
            with self.subTest(ending):
                song = self.dir / f"song.{ending}"
                ffmpeg("-i", self.clip, "-i", self.dir / "cover.png", "-map", "0:a", "-map", 1, "-c:v", "copy",
                       "-disposition:v", "attached_pic", song)
                self.run_script("level_audio.py", song)
                self.assertEqual(sorted(probe(self.dir / f"song-leveled.{ending}")["kinds"]), ["audio", "video"])

    def loudness_gap(self, path):
        """Difference in average volume between the loud and quiet halves."""
        return mean_volume(path, 4, 1.5) - mean_volume(path, 0.5, 1.5)

    def test_refuses_what_it_cannot_do(self):
        for args, message in (((self.silent,), "no audio"), ((self.clip, "-o", "a.avi"), "can't write .avi")):
            with self.subTest(message):
                self.assertIn(message, self.run_script("level_audio.py", *args, ok=False))

    def test_unusual_input_types_become_mkv(self):
        source = self.dir / "a.ts"
        ffmpeg("-i", self.clip, "-c", "copy", source)
        self.run_script("level_audio.py", source)
        self.assertEqual(probe(self.dir / "a-leveled.mkv")["kinds"], ["video", "audio"])

    def test_sound_files(self):
        self.run_script("level_audio.py", self.tone, "-o", self.dir)
        self.assertAlmostEqual(probe(self.dir / "tone-leveled.wav")["seconds"], 3, delta=0.1)


    def test_a_very_short_sound_is_not_just_called_silent(self):
        ffmpeg("-i", self.tone, "-t", 0.2, self.dir / "blip.wav")
        self.assertIn("shorter than 0.4 seconds", self.run_script("level_audio.py", "blip.wav"))


if __name__ == "__main__":
    unittest.main()
