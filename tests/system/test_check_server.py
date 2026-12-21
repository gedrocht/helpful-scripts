import contextlib
import io
import subprocess
import sys
import unittest
from collections import namedtuple
from unittest import mock

from tests.helpers import ScriptTest

import check_server

Usage = namedtuple("Usage", "total used free")
Slots = namedtuple("Slots", "f_files f_favail")
MOUNTS = r"""/dev/sda1 / ext4 rw 0 0
/dev/sda1 /home/bind ext4 rw 0 0
/dev/sdb1 /mnt/my\040disk xfs rw 0 0
/dev/loop0 /snap/core squashfs ro 0 0
tmpfs /run tmpfs rw 0 0
nas:/share /mnt/nas nfs4 rw 0 0
//nas/share /mnt/windows cifs rw 0 0
tank/data /tank zfs rw 0 0
"""
MEMORY = "MemTotal: 1000 kB\nMemFree: 10 kB\nMemAvailable: {} kB\nSwapTotal: {} kB\nSwapFree: 50 kB\n"


def problems(results):
    return [message for problem, message in results if problem]


class CheckServerTest(ScriptTest):
    category = "system"

    def test_finds_real_disks_only(self):
        self.assertEqual(check_server.find_mounts(MOUNTS), ["/", "/mnt/my disk", "/tank"])

    def disks(self, usage, slots):
        with mock.patch.object(check_server.shutil, "disk_usage", return_value=usage), \
                mock.patch.object(check_server.os, "statvfs", return_value=slots, create=True):
            return list(check_server.check_disks(["/"], 85))

    def test_disks(self):
        self.assertEqual(problems(self.disks(Usage(100, 80, 20), Slots(10, 9))), [])
        # 10 of 100 are reserved for root, so 80 used and 10 free is nearly 89% full.
        self.assertIn("89% full", problems(self.disks(Usage(100, 80, 10), Slots(0, 0)))[0])
        self.assertIn("inodes", problems(self.disks(Usage(100, 10, 90), Slots(100, 2)))[0])
        self.assertEqual(self.disks(Usage(0, 0, 0), Slots(0, 0)), [])

    def test_a_disk_that_cannot_be_read_is_a_problem(self):
        with mock.patch.object(check_server.shutil, "disk_usage", side_effect=OSError(5, "Input/output error")):
            self.assertIn("Input/output error", problems(check_server.check_disks(["/x"], 85))[0])

    def test_memory_and_swap(self):
        self.assertEqual(problems(check_server.check_memory(MEMORY.format(500, 0), 90)), [])
        self.assertEqual(len(problems(check_server.check_memory(MEMORY.format(50, 1000), 90))), 2)

    def test_load_uses_the_long_average(self):
        self.assertEqual(problems(check_server.check_load((50, 20, 1), 2, 1.5)), [])
        self.assertTrue(problems(check_server.check_load((0, 0, 3), 2, 1.5)))

    def test_services(self):
        answers = {"list-units": "foo.service loaded failed failed Foo\n", "is-active": "inactive\n"}
        with mock.patch.object(check_server, "systemctl", lambda *words: answers[words[0]]):
            self.assertEqual(problems(check_server.check_services(["nginx"])),
                             ["Services: failed: foo.service", "Service nginx: inactive"])
            answers.update({"list-units": "", "is-active": "active\n"})
            self.assertEqual(problems(check_server.check_services(["nginx"])), [])
        with mock.patch.object(check_server, "systemctl", return_value=None):
            self.assertEqual(problems(check_server.check_services([])), [])
            self.assertTrue(problems(check_server.check_services(["nginx"])))

    def test_systemctl(self):
        with mock.patch.object(check_server.shutil, "which", return_value=None):
            self.assertIsNone(check_server.systemctl("x"))
        with mock.patch.object(check_server.shutil, "which", return_value="x"), \
                mock.patch.object(check_server.Path, "is_dir", return_value=True), \
                mock.patch.object(check_server.subprocess, "run") as run:
            run.return_value.stdout = b"active\n"
            self.assertEqual(check_server.systemctl("x"), "active\n")
            run.side_effect = subprocess.TimeoutExpired("x", 30)
            self.assertIsNone(check_server.systemctl("x"))

    def test_restart(self):
        marker = self.dir / "reboot-required"
        self.assertEqual(problems(check_server.check_reboot(marker)), [])
        self.make({"reboot-required": ""})
        self.assertEqual(problems(check_server.check_reboot(marker)), ["Restart needed to finish updates"])
        self.make({"reboot-required.pkgs": "linux-base\nlibc6\nlibc6\n"})
        self.assertIn(": libc6, linux-base", problems(check_server.check_reboot(marker))[0])

    @unittest.skipUnless(sys.platform.startswith("linux"), "only works on Linux")
    def test_on_this_computer(self):
        relaxed = ["--disk", 100, "--memory", 100, "--load", 1000, "--ignore-restart"]
        with mock.patch("sys.argv", ["x", *map(str, relaxed)]), \
                mock.patch.object(check_server, "check_services", return_value=[(False, "Services: fine")]):
            self.assertIn("0 problem(s) found", self.main())
            sys.argv.append("--quiet")
            self.assertEqual(self.main(), "")
        text = self.run_script("check_server.py", "--memory", 1, "--load", 0, "--quiet", ok=False)
        self.assertIn("PROBLEM Load", text)
        self.assertNotIn("ok  ", text)

    def main(self):
        """Run main in this process and return what it prints."""
        output = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        with contextlib.redirect_stdout(output):
            check_server.main()
        output.flush()
        return output.buffer.getvalue().decode()

    @unittest.skipIf(sys.platform.startswith("linux"), "works on Linux")
    def test_elsewhere(self):
        self.assertIn("only works on Linux", self.run_script("check_server.py", ok=False))

    def test_wrong_options(self):
        for options in (["--disk", 0], ["--memory", 101], ["--load", "nan"], ["--load", -1], ["--disk", "nan"]):
            self.assertIn("usage:", self.run_script("check_server.py", *options, ok=False))


if __name__ == "__main__":
    unittest.main()
