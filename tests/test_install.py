"""Exercise the release exactly as it is piped to Bash in a private test home."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
from bundle import build


class InstallTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.home = base / "home with spaces"
        self.home.mkdir()
        self.tmp = base / "temp"
        self.tmp.mkdir()
        self.term = self.home / ".termux"
        self.root = self.home / ".config/termux-dune"
        self.rc = self.home / ".bashrc"
        self.props = self.term / "termux.properties"
        self.colors = self.term / "colors.properties"
        self.font = self.term / "font.ttf"
        self.prefix = base / "usr"
        self.ttf = self.prefix / "share/fonts/TTF/DejaVuSansMono.ttf"
        self.ttf.parent.mkdir(parents=True)
        self.ttf.write_bytes(b"test font")
        self.bin = self.prefix / "bin"
        self.bin.mkdir()
        self.env = {
            "PATH": str(self.bin) + ":" + os.environ["PATH"],
            "HOME": str(self.home), "PREFIX": str(self.prefix),
            "TMPDIR": str(self.tmp), "TERM": "xterm-256color", "HISTFILE": "/dev/null",
        }
        self.stub("pkg", "exit 81")
        self.stub("termux-reload-settings", "exit 0")

    def stub(self, name, body):
        path = self.bin / name
        path.write_text(f"#!{shutil.which('bash')}\n{body}\n")
        path.chmod(0o700)

    def run_cmd(self, *args, data=b"", ok=True):
        proc = subprocess.run(args, input=data, cwd=self.home, env=self.env,
                              capture_output=True, timeout=20)
        if ok:
            self.assertEqual(proc.returncode, 0, proc.stderr.decode())
        else:
            self.assertNotEqual(proc.returncode, 0)
        return proc.stdout

    def install(self, ok=True):
        self.run_cmd("bash", data=build(), ok=ok)
        self.assertEqual(list(self.tmp.iterdir()), [])

    def bash(self, command):
        return self.run_cmd("bash", "--noprofile", "--rcfile", str(self.rc), "-ic", command)

    def test_empty_install_theme_reinstall_restore(self):
        self.install()
        self.assertEqual(self.font.read_bytes(), b"test font")
        props = self.props.read_text().split("extra-keys = ")[-1].splitlines()[0]
        keys = json.loads(props)
        self.assertEqual([len(row) for row in keys], [7, 7])
        self.assertEqual(keys[0][0]["key"], "F12")
        self.assertIn(b"D U N E", self.bash("dune art"))
        self.bash("dune-ui theme oasis")
        self.bash("dune-ui compact")
        first = (self.root / "active").read_bytes()
        self.install()
        self.assertEqual(first, (self.root / "active").read_bytes())
        self.assertEqual(self.rc.read_text().count("# >>> termux-dune >>>"), 1)
        self.assertTrue(self.colors.read_text().startswith("# DUNE oasis"))
        self.assertTrue((self.root / "compact").exists())
        self.bash("dune-ui restore")
        for path in (self.rc, self.colors, self.props, self.font, self.root / "active"):
            self.assertFalse(path.exists(), path)

    def test_existing_config_and_edits(self):
        self.term.mkdir()
        self.rc.write_text("export PROJECT=hello")
        self.props.write_text("bell-character = beep\nextra-keys = [[TAB]]\n")
        self.colors.write_bytes(b"old palette\n")
        self.font.write_bytes(b"old font")
        self.rc.chmod(0o640)
        self.run_cmd("bash", str(REPO / "install.sh"))
        self.assertEqual(self.bash('printf "%s" "$PROJECT"'), b"hello")
        with self.rc.open("a") as f:
            f.write("export ADDED=1\n")
        self.bash("dune-ui restore")
        self.assertEqual(self.rc.read_text(), "export PROJECT=hello\nexport ADDED=1\n")
        self.assertEqual(self.rc.stat().st_mode & 0o777, 0o640)
        self.assertEqual(self.props.read_text(), "bell-character = beep\nextra-keys = [[TAB]]\n")
        self.assertEqual(self.colors.read_bytes(), b"old palette\n")
        self.assertEqual(self.font.read_bytes(), b"old font")

    def test_reload_failure_rolls_back(self):
        self.stub("termux-reload-settings", "exit 1")
        self.rc.write_text("export HELLO=world\n")
        self.install(ok=False)
        self.assertEqual(self.rc.read_text(), "export HELLO=world\n")
        self.assertFalse(self.colors.exists())
        self.assertFalse((self.root / "active").exists())

    def test_linked_rc_is_untouched(self):
        target = self.home / "dotfile"
        target.write_text("original\n")
        self.rc.symlink_to(target)
        self.install(ok=False)
        self.assertTrue(self.rc.is_symlink())
        self.assertEqual(target.read_text(), "original\n")

    def test_missing_font(self):
        self.ttf.unlink()
        self.stub("pkg", '[[ "$*" == "install -y ttf-dejavu" ]] || exit 2\n'
                         'echo DejaVu > "$PREFIX/share/fonts/TTF/DejaVuSansMono.ttf"')
        self.install()
        self.assertEqual(self.font.read_text(), "DejaVu\n")

    def test_damaged_download(self):
        data = build()
        self.run_cmd("bash", data=data[:len(data)//2], ok=False)
        self.run_cmd("bash", data=data.replace(b"Ember", b"Emeer").replace(b"oasis", b"ozsis", 1), ok=False)
        self.assertFalse(self.rc.exists())

    def test_existing_dune_command(self):
        self.stub("dune", "echo external")
        self.install()
        self.assertEqual(self.bash("dune"), b"external\n")
        self.assertIn(b"D U N E", self.bash("dune-ui art"))


if __name__ == "__main__":
    unittest.main()
