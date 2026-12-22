"""Tests for guard_secrets.py. Run: python3 .claude/hooks/guard_secrets_test.py

Every test runs against a throwaway git repo holding FAKE secret files.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest

GUARD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "guard_secrets.py")
ENV_TOKEN = "fake-env-token-9876543210"


class GuardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.repo = cls.tmp.name
        subprocess.run(["git", "init", "-q", cls.repo], check=True)
        for name in (".env", ".env.production.local"):
            with open(os.path.join(cls.repo, name), "w") as f:
                f.write(f"API_TOKEN={ENV_TOKEN}\nREGION=ap-southeast-1\n")
        with open(os.path.join(cls.repo, "sample.private"), "w") as f:
            f.write("fake")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_guard(self, event, *args):
        return subprocess.run(
            [sys.executable, GUARD, *args], input=json.dumps(event), capture_output=True, text=True,
            cwd=self.repo, env=dict(os.environ, CLAUDE_PROJECT_DIR=self.repo),
        )

    def tool(self, name, **args):
        return self.run_guard({"tool_name": name, "tool_input": args}).returncode

    def codex_event(self, tool, command):
        return {"session_id": "s", "turn_id": "t", "transcript_path": "/tmp/r.jsonl", "cwd": self.repo,
                "hook_event_name": "PreToolUse", "model": "m", "permission_mode": "default",
                "tool_name": tool, "tool_input": {"command": command}}

    def post(self, response):
        return self.run_guard({"tool_name": "Bash", "tool_response": response}, "--post").returncode

    def test_codex_real_payloads_and_unexpected_shapes(self):
        self.assertEqual(self.run_guard(self.codex_event("Bash", "ls")).returncode, 0)
        patch = "*** Begin Patch\n*** Update File: CLAUDE.md\n@@\n-a\n+b\n*** End Patch"
        self.assertEqual(self.run_guard(self.codex_event("apply_patch", patch)).returncode, 0)
        for odd in [{"tool_name": "Bash", "tool_input": {"command": ["ls"]}},
                    {"tool_name": "Bash", "tool_input": "ls"},
                    {"tool_name": "apply_patch", "tool_input": {"input": patch}}]:
            self.assertEqual(self.run_guard(odd).returncode, 2, odd)

    def test_blocks_shell_routes_into_secret_files(self):
        for command in [
            "head -5 .env", "cp .env /tmp/x", "ls *.pem", "cat .env.production.local", "cat .env.local",
            "cat sample.private", "ls **/.env*", f"echo {ENV_TOKEN} > notes.txt", "cat android/key.properties", "cat release.jks",
            "printenv", "env | grep KEY", "python3 -c 'print(open(\".env\").read())'",
        ]:
            self.assertEqual(self.tool("Bash", command=command), 2, command)

    def test_allows_everyday_commands_and_templates(self):
        for command in [
            "flutter test", "flutter analyze lib test", "git status --short", "set -euo pipefail; ls",
            "cat .env.example", "cat .env.template", "cat .env.templete", "cp .env.sample /tmp/env.sample",
            "env FOO=1 flutter test", "ls .dart_tool",
        ]:
            self.assertEqual(self.tool("Bash", command=command), 0, command)

    def test_read_write_and_codex_patch(self):
        self.assertEqual(self.tool("Read", file_path=f"{self.repo}/.env.production.local"), 2)
        self.assertEqual(self.tool("Read", file_path=f"{self.repo}/.env.example"), 0)
        self.assertEqual(self.tool("Write", file_path=f"{self.repo}/notes.md", content=f"tok {ENV_TOKEN}"), 2)
        self.assertEqual(self.tool("Edit", file_path=f"{self.repo}/x.dart", new_string="k = '-----BEGIN RSA PRIVATE KEY-----'"), 2)
        self.assertEqual(self.tool("Write", file_path=f"{self.repo}/lib/x.dart", content="int x = 1;"), 0)
        patch = "*** Begin Patch\n*** Update File: .env\n+X=1\n*** End Patch"
        self.assertEqual(self.tool("apply_patch", command=patch), 2)
        patch = "*** Begin Patch\n*** Add File: test/y_test.dart\n+void main() {}\n*** End Patch"
        self.assertEqual(self.tool("apply_patch", command=patch), 0)

    def test_codex_relative_patch_paths_resolve_against_its_cwd(self):
        own = "*** Begin Patch\n*** Update File: .claude/hooks/guard_secrets.py\n+PRIVATE = '-----BEGIN PRIVATE KEY-----'\n*** End Patch"
        self.assertEqual(self.run_guard({"tool_name": "apply_patch", "tool_input": {"command": own}, "cwd": self.repo}).returncode, 0)
        leak = "*** Begin Patch\n*** Update File: .env.local\n+X = 1\n*** End Patch"
        self.assertEqual(self.run_guard({"tool_name": "apply_patch", "tool_input": {"command": leak}, "cwd": self.repo}).returncode, 2)

    def test_key_dirs_lists_secret_paths_without_contents(self):
        out = subprocess.run([sys.executable, GUARD, "--key-dirs", self.repo], capture_output=True, text=True).stdout
        paths = [os.path.realpath(x) for x in out.split()]
        for name in (".env", ".env.production.local", "sample.private"):
            self.assertIn(os.path.realpath(os.path.join(self.repo, name)), paths)
        self.assertNotIn(ENV_TOKEN, out)
        os.makedirs(os.path.join(self.repo, "android", "app"), exist_ok=True)
        open(os.path.join(self.repo, "android", "key.properties"), "w").close()
        out = subprocess.run([sys.executable, GUARD, "--key-dirs", self.repo], capture_output=True, text=True).stdout
        self.assertIn("key.properties", out)

    def test_internal_error_fails_closed(self):
        self.assertEqual(self.run_guard({"tool_name": "Bash", "tool_input": None}).returncode, 2)
        bad = subprocess.run([sys.executable, GUARD], input="not json", capture_output=True, text=True, cwd=self.repo)
        self.assertEqual(bad.returncode, 2)

    def test_post_flags_secret_values_and_private_keys(self):
        self.assertEqual(self.post({"stdout": f"t={ENV_TOKEN}"}), 2)
        self.assertEqual(self.post("-----BEGIN PRIVATE KEY-----\nabc"), 2)
        self.assertEqual(self.post("REGION=ap-southeast-1 not-a-secret-value 3 passed"), 0)


if __name__ == "__main__":
    unittest.main()
