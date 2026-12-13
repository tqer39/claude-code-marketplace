"""フックの対象選別と、違反・自動修正がコミットを止めることを確認する。"""
# cspell:ignore textlintrc qzxinvalidword

import importlib.util
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import tracemalloc
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("run_hook", Path(__file__).with_name("run-hook.py"))
hooks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hooks)


class HookTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.previous = Path.cwd()
        os.chdir(self.directory.name)
        subprocess.run(["git", "init", "-q"], check=True)

    def tearDown(self):
        os.chdir(self.previous)
        self.directory.cleanup()

    def write(self, name, content):
        path = Path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return name

    def test_file_types_and_exclusions(self):
        files = [
            self.write("space name.md", b"# Title\n"),
            self.write(".claude/guide.md", b"# Guide\n"),
            self.write("nested/package.json", b"{}\n"),
            self.write("package.json", b"{}\n"),
            self.write("image.bin", b"\x00\xff"),
            self.write("script", b"#!/bin/sh\necho test\n"),
            "deleted.md",
        ]
        Path("script").chmod(0o755)
        Path("link.md").symlink_to("space name.md")
        files.append("link.md")
        self.assertEqual(hooks.select_files("textlint", files), ["space name.md"])
        self.assertEqual(hooks.select_files("shellcheck", files), ["script"])
        self.assertEqual(hooks.select_files("biome", files), ["package.json"])
        self.assertEqual(hooks.select_files("markdownlint", files), files[:2])
        self.assertNotIn("image.bin", hooks.select_files("detect-private-key", files))

    def test_empty_and_deleted_files_skip_commands(self):
        self.assertEqual(hooks.run_hook("textlint", ["deleted.md"]), 0)
        self.assertEqual(hooks.run_hook("renovate", []), 0)

    def test_private_key_rejected(self):
        # 実在する秘密鍵を使わず、検出マーカーだけで検証する。
        name = self.write("key.txt", b"-----BEGIN " + b"RSA PRIVATE KEY-----\n")
        self.assertNotEqual(hooks.run_hook("detect-private-key", [name]), 0)

    def test_other_linters_reject_violations(self):
        Path("node_modules").symlink_to(self.previous / "node_modules", target_is_directory=True)
        self.write(".textlintrc", (self.previous / ".textlintrc").read_bytes())
        for hook, filename, content in [
            ("cspell", "spelling.txt", b"qzxinvalidword\n"),
            ("markdownlint", "heading.md", b"#Heading\n"),
            ("textlint", "sentence.txt", "これはとてもとても便利です。\n".encode()),
            ("shellcheck", "invalid.sh", b"#!/bin/sh\necho $undefined\n"),
            ("biome", "invalid.json", b"{broken}\n"),
            ("renovate", "renovate.json", b'{"enabled":"invalid"}\n'),
        ]:
            with self.subTest(hook=hook):
                name = self.write(filename, content)
                self.assertNotEqual(hooks.run_hook(hook, [name]), 0)

    def test_aws_secret_rejected(self):
        # 自作のダミー値で環境変数由来の検出を確認する。
        secret = "synthetic-test-value-" * 2
        name = self.write("credentials.txt", secret.encode() + b"\n")
        with patch.dict(os.environ, {"AWS_SECRET_ACCESS_KEY": secret}):
            self.assertNotEqual(hooks.run_hook("detect-aws-credentials", [name]), 0)

    def test_missing_node_dependencies_fail(self):
        script = self.write("scripts/run-hook.py", (self.previous / "scripts/run-hook.py").read_bytes())
        name = self.write("message.txt", b"Hello\n")
        result = subprocess.run([sys.executable, script, "cspell", name], capture_output=True, text=True, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("npm install", result.stderr)

    def test_fixes_fail_until_rechecked(self):
        for hook, content, fixed in [
            ("trailing-whitespace", b"text \n", b"text\n"),
            ("end-of-file-fixer", b"text", b"text\n"),
            ("mixed-line-ending", b"first\r\nsecond\n", b"first\nsecond\n"),
        ]:
            with self.subTest(hook=hook):
                name = self.write("space name.txt", content)
                self.assertNotEqual(hooks.run_hook(hook, [name]), 0)
                self.assertEqual(Path(name).read_bytes(), fixed)
                self.assertEqual(hooks.run_hook(hook, [name]), 0)

    def test_added_large_file_rejected(self):
        name = self.write("large.bin", b"x" * (512 * 1024 + 1))
        subprocess.run(["git", "add", "--", name], check=True)
        self.assertNotEqual(hooks.run_hook("check-added-large-files", [name]), 0)

    def test_large_file_check_uses_bounded_memory(self):
        name = "large.bin"
        with open(name, "wb") as source:
            source.truncate(64 * 1024 * 1024)
        subprocess.run(["git", "add", "--", name], check=True)
        tracemalloc.start()
        try:
            result = hooks.run_hook("check-added-large-files", [name])
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assertNotEqual(result, 0)
        self.assertLess(peak, 8 * 1024 * 1024)

    def prepare_lefthook(self):
        config = (self.previous / "lefthook.yml").read_text()
        binary = self.previous / "node_modules/.bin/lefthook"
        config = config.replace("mise exec -- npx --no-install lefthook", shlex.quote(str(binary)))
        for script in (self.previous / "scripts/commit-msg").glob("*.sh"):
            content = script.read_text().replace("scripts/run-hook.py", shlex.quote(str(self.previous / "scripts/run-hook.py")))
            self.write("scripts/commit-msg/" + script.name, content.encode())
        for script in ["scripts/run-hook.py"]:
            config = config.replace(script, shlex.quote(str(self.previous / script)))
        Path("lefthook.yml").write_text(config)
        return str(binary)

    def lefthook(self, *args):
        binary = self.prepare_lefthook()
        return subprocess.run(
            [binary, "run", *args, "--no-auto-install"],
            check=False,
            capture_output=True,
            text=True,
        )

    def test_normal_commit_rejects_invalid_messages(self):
        binary = self.prepare_lefthook()
        subprocess.run([binary, "install"], check=True, capture_output=True)
        name = self.write("data.bin", b"\x00\xff")
        subprocess.run(["git", "add", "--", name], check=True)
        command = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "--cleanup=verbatim", "-m"]
        marker = "-----BEGIN " + "RSA PRIVATE KEY-----"
        secret = "synthetic-message-secret-" * 2
        for content, expected in [
            (marker, "Private key found"),
            (secret, "AWS secret found"),
            ("説明\r\n", "fixed mixed line endings"),
        ]:
            with self.subTest(expected=expected), patch.dict(os.environ, {"AWS_SECRET_ACCESS_KEY": secret}):
                rejected = subprocess.run([*command, "fix: 更新\n\n" + content + "\n"], capture_output=True, text=True, check=False)
                self.assertNotEqual(rejected.returncode, 0, rejected.stdout + rejected.stderr)
                self.assertIn(expected, rejected.stdout + rejected.stderr)
                self.assertNotEqual(subprocess.run(["git", "rev-parse", "--verify", "HEAD"], capture_output=True).returncode, 0)
        accepted = subprocess.run([*command, "fix: 更新"], capture_output=True, text=True, check=False)
        self.assertEqual(accepted.returncode, 0, accepted.stdout + accepted.stderr)

    def test_lefthook_staged_and_all_files(self):
        name = self.write("space name.txt", b"text \n")
        subprocess.run(["git", "add", "--", name], check=True)
        result = self.lefthook("pre-commit", "--job", "trailing-whitespace")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(Path(name).read_bytes(), b"text\n")
        self.assertEqual(subprocess.check_output(["git", "show", ":" + name]), b"text \n")
        # ステージ済み差分がない CI でも --all-files により違反を検出する。
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "初期化"], check=True)
        self.write(name, b"text \n")
        result = self.lefthook("pre-commit", "--job", "trailing-whitespace", "--all-files", "--force")
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(Path(name).read_bytes(), b"text\n")

    def test_formatter_changes_fail_without_staging(self):
        name = self.write("space name.yaml", b"key:    value\n")
        subprocess.run(["git", "add", "--", name], check=True)
        self.assertNotEqual(hooks.run_hook("prettier", [name]), 0)
        self.assertEqual(Path(name).read_bytes(), b"key: value\n")
        staged = subprocess.check_output(["git", "show", ":space name.yaml"])
        self.assertEqual(staged, b"key:    value\n")
        self.assertEqual(hooks.run_hook("prettier", [name]), 0)

    def test_unstaged_changes_are_preserved(self):
        name = self.write("partial.txt", b"original\n")
        subprocess.run(["git", "add", "--", name], check=True)
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "初期化"], check=True)
        self.write(name, b"staged\n")
        subprocess.run(["git", "add", "--", name], check=True)
        self.write(name, b"unstaged \n")
        result = self.lefthook("pre-commit", "--job", "trailing-whitespace")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(Path(name).read_bytes(), b"unstaged \n")
        self.assertEqual(subprocess.check_output(["git", "show", ":" + name]), b"staged\n")

    def test_all_files_lint_checks_unstaged_contents(self):
        name = self.write("partial.txt", b"original\n")
        subprocess.run(["git", "add", "--", name], check=True)
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "初期化"], check=True)
        self.write(name, b"Hello\n")
        subprocess.run(["git", "add", "--", name], check=True)
        self.write(name, b"World \n")
        self.prepare_lefthook()
        Path("node_modules").symlink_to(self.previous / "node_modules", target_is_directory=True)
        self.write("package.json", (self.previous / "package.json").read_bytes())
        self.write(".textlintrc", (self.previous / ".textlintrc").read_bytes())
        result = subprocess.run(["npm", "run", "lint"], capture_output=True, text=True, check=False)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(Path(name).read_bytes(), b"World\n")
        self.assertEqual(subprocess.check_output(["git", "show", ":" + name]), b"Hello\n")
        result = subprocess.run(["npm", "run", "lint"], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_commit_message_bumps_plugin(self):
        name = self.write("plugins/demo/.claude-plugin/plugin.json", b'{"version":"1.2.3"}\n')
        self.write("plugins/demo/command.md", b"# Demo\n")
        subprocess.run(["git", "add", "plugins/demo"], check=True)
        message = self.write(".git/commit message", "fix: 修正\n".encode())
        result = self.lefthook("commit-msg", message)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        import json

        self.assertEqual(json.loads(Path(name).read_text())["version"], "1.2.4")
        staged = subprocess.check_output(["git", "show", ":" + name])
        self.assertEqual(json.loads(staged)["version"], "1.2.4")


if __name__ == "__main__":
    unittest.main()
