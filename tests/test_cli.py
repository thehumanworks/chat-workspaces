"""Black-box tests for the installed command; never invoke a real harness."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

CHAT = shutil.which("chat")
AGENTS = ("pi", "codex", "cursor-agent", "agent", "claude")


class ChatTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.bin = self.base / "bin"
        self.bin.mkdir()
        for name in AGENTS:
            prog = self.bin / name
            prog.write_text(f"#!{sys.executable}\n" + """
import json, os, sys
from pathlib import Path
Path("args.json").write_text(json.dumps(sys.argv[1:]))
print(os.getcwd(), flush=True)
if os.environ.get("WAIT"):
    sys.stdin.readline()
sys.exit(int(os.environ.get("STATUS", "0")))
""")
            prog.chmod(0o755)
        # Relative PATH also tests executable lookup before entering the workspace.
        self.env = dict(os.environ, HOME=str(self.base), XDG_DATA_HOME=str(self.base / "data"),
                        PATH="bin:" + os.environ["PATH"])
        self.root = self.base / "data/chat/workspaces"

    def chat(self, *args, ok=True, answer="", **env):
        p = subprocess.run([CHAT, *args], cwd=self.base, env=self.env | env, text=True,
                           input=answer, capture_output=True, timeout=10)
        self.assertEqual(p.returncode == 0, ok, (p.stdout, p.stderr))
        return p

    def new(self, agent="pi", *args):
        return Path(self.chat(agent, *args).stdout.strip())

    def test_passthrough(self):
        args = ("--help", "", "two words", "--", "-x", "*", "$(exit 1)", "a\nb")
        for agent in AGENTS:
            p = self.new(agent, *args)
            self.assertEqual(p.parent, self.root)
            self.assertEqual(json.loads((p / "args.json").read_text()), list(args))
            self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(self.root.stat().st_mode), 0o700)
        self.assertEqual(self.chat("pi", STATUS="37", ok=False).returncode, 37)

    def test_help_missing_agent_and_empty_list(self):
        self.assertIn("promote", self.chat("--help").stdout)
        self.assertIn("destination", self.chat("promote", "--help").stdout)
        self.assertIn("destination", self.chat("help", "promote").stdout)
        self.assertIn("promote", self.chat().stdout)
        self.assertEqual(len(self.chat("list").stdout.splitlines()), 1)
        self.assertEqual(self.chat("pi", PATH="/nonexistent", ok=False).returncode, 127)
        self.chat("missing", ok=False)
        self.chat("path", ok=False)
        self.assertFalse(self.root.exists())

    def test_new_list_path_promote(self):
        with ThreadPoolExecutor(4) as pool:
            paths = list(pool.map(self.new, ["codex"] * 4))
        self.assertEqual(len(set(paths)), 4)
        p = paths[0]
        self.assertIn(p.name + "\tcodex\t", self.chat("list").stdout)
        self.assertEqual(self.chat("path", p.name).stdout.strip(), str(p))
        target = self.base / "new project"
        target.mkdir()
        self.chat("promote", p.name, str(target), ok=False)
        target.rmdir()
        target.symlink_to(self.base / "missing")
        self.chat("promote", p.name, str(target), ok=False)
        target.unlink()
        self.chat("promote", p.name, str(self.root / "other"), ok=False)
        self.chat("promote", p.name, str(target))
        self.assertTrue((target / "args.json").is_file())
        self.assertFalse(p.exists())
        self.assertNotIn(p.name, self.chat("list").stdout)

    def test_discard(self):
        p = self.new()
        for answer in ("", "y\n", "no\n"):
            self.assertIn(str(p), self.chat("discard", p.name, answer=answer, ok=False).stderr)
            self.assertTrue(p.is_dir())
        (p / "link").symlink_to(self.bin)
        self.chat("discard", p.name, answer="yes\n")
        self.assertFalse(p.exists())
        self.assertTrue((self.bin / "pi").is_file())

    def test_reject_unmanaged_and_symlink(self):
        p = self.new()
        (self.root / "notes").mkdir()
        self.chat("discard", "notes", answer="yes\n", ok=False)
        self.chat("discard", "../workspaces", answer="yes\n", ok=False)
        shutil.rmtree(p)
        p.symlink_to(self.bin)
        self.chat("discard", p.name, answer="yes\n", ok=False)
        self.assertNotIn(p.name, self.chat("list").stdout)
        self.root.chmod(0o755)
        self.chat("pi", ok=False)

    def test_active_workspace(self):
        with subprocess.Popen([CHAT, "pi"], cwd=self.base, env=self.env | {"WAIT": "1"},
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True) as child:
            try:
                p = Path(child.stdout.readline().strip())
                self.assertTrue(p.is_dir())
                self.chat("discard", p.name, answer="yes\n", ok=False)
                self.chat("promote", p.name, str(self.base / "project"), ok=False)
            finally:
                child.communicate("\n", timeout=5)
        self.chat("discard", p.name, answer="yes\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
